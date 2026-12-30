from unittest.mock import Mock, patch

import pytest
import requests

from register_satellite.client import RegisterAPIError, RegisterClient

HEADERS = {'X-API-Key': 'test-key'}


def response(status_code, json_data=None, content=b''):
    r = Mock(status_code=status_code, content=content, headers={})
    r.json.side_effect = lambda: json_data if json_data is not None else (_ for _ in ()).throw(ValueError)
    r.text = '' if json_data is None else str(json_data)
    return r


@pytest.fixture
def client():
    return RegisterClient('https://register.example.com/', 'test-key')     # a trailing / is dropped


@patch('register_satellite.client.requests.get')
def test_get(mock_get, client):
    mock_get.return_value = response(200, json_data=[{'id': 7}])
    assert client.get('test-suites/', params={'design_id': 3}).json() == [{'id': 7}]
    mock_get.assert_called_once_with('https://register.example.com/api/v1/test-suites/', headers=HEADERS,
                                     timeout=10, params={'design_id': 3})


@patch('register_satellite.client.requests.get')
def test_error_message_and_status(mock_get, client):
    mock_get.return_value = response(403, json_data={'message': 'API key does not have access'})
    with pytest.raises(RegisterAPIError) as e:
        client.get('test-suites/')
    assert (e.value.status_code, e.value.message) == (403, 'API key does not have access')


@patch('register_satellite.client.requests.get')
def test_error_without_message(mock_get, client):
    mock_get.return_value = response(404, json_data={'detail': 'Not Found'})
    with pytest.raises(RegisterAPIError) as e:
        client.get('test-suites/999/download/')
    assert e.value.status_code == 404


@patch('register_satellite.client.requests.get')
def test_error_that_is_not_json(mock_get, client):
    mock_get.return_value = response(502)
    with pytest.raises(RegisterAPIError) as e:
        client.get('designs/')
    assert e.value.status_code == 502


@pytest.mark.parametrize('url, key', [('', 'test-key'), ('https://register.example.com', ''), (None, None)])
@patch('register_satellite.client.requests.get')
def test_missing_config_raises_without_a_network_call(mock_get, url, key):
    with pytest.raises(RegisterAPIError) as e:
        RegisterClient(url, key).get('designs/')
    assert e.value.status_code is None
    mock_get.assert_not_called()


@patch('register_satellite.client.requests.post')
def test_created_is_not_an_error(mock_post, client):
    """An upload answers 201 Created."""
    mock_post.return_value = response(201, json_data={'id': 3})
    assert client.post('reflow/sessions/', json={'a': 1}).json() == {'id': 3}


@patch('register_satellite.client.requests.post')
def test_post_multipart(mock_post, client):
    mock_post.return_value = response(201, json_data={})
    files = {'log_file': ('log.csv', b'time,elapsed_s', 'text/csv')}
    client.post('reflow/sessions/', data={'data': '{}'}, files=files)
    mock_post.assert_called_once_with('https://register.example.com/api/v1/reflow/sessions/', headers=HEADERS,
                                      timeout=10, data={'data': '{}'}, files=files)


@patch('register_satellite.client.requests.post')
def test_verify_operator(mock_post, client):
    profile = {'id': 5, 'email': 'op@example.com', 'full_name': 'Op Erator', 'avatar_type': 'gravatar', 'is_staff': True}
    mock_post.return_value = response(200, json_data=profile)
    assert client.verify_operator('op@example.com', 'hunter2') == profile
    mock_post.assert_called_once_with('https://register.example.com/api/v1/auth/verify/', headers=HEADERS,
                                      timeout=10, json={'email': 'op@example.com', 'password': 'hunter2'})


@pytest.mark.parametrize('status, message', [(401, 'Invalid email or password'), (403, 'User is not a staff member')])
@patch('register_satellite.client.requests.post')
def test_verify_operator_rejected(mock_post, client, status, message):
    mock_post.return_value = response(status, json_data={'message': message})
    with pytest.raises(RegisterAPIError) as e:
        client.verify_operator('op@example.com', 'wrong')
    assert e.value.status_code == status


@pytest.mark.parametrize('error', [requests.ConnectionError('refused'), requests.Timeout('timed out')])
@patch('register_satellite.client.requests.post')
def test_unreachable_has_no_status_code(mock_post, client, error):
    """RegisterAuthBackend uses status_code None to tell "cannot reach Register" (check the
    local password) from "Register said no" (do not)."""
    mock_post.side_effect = error
    with pytest.raises(RegisterAPIError) as e:
        client.verify_operator('op@example.com', 'hunter2')
    assert e.value.status_code is None


def test_from_settings(settings):
    settings.REGISTER_API_URL, settings.REGISTER_API_KEY = 'https://r.example.com/', 'k'
    c = RegisterClient.from_settings()
    assert (c.base_url, c.api_key) == ('https://r.example.com', 'k')


@patch('register_satellite.client.requests.post')
def test_device_key_refused(mock_post, client):
    """The body that Register's API key check returns, before it looks at the operator."""
    mock_post.return_value = response(401, json_data={'detail': 'Unauthorized'})
    with pytest.raises(RegisterAPIError) as e:
        client.verify_operator('op@example.com', 'hunter2')
    assert (e.value.status_code, e.value.device_key_refused) == (401, True)

    mock_post.return_value = response(401, json_data={'message': 'Invalid email or password'})
    with pytest.raises(RegisterAPIError) as e:
        client.verify_operator('op@example.com', 'wrong')
    assert not e.value.device_key_refused
