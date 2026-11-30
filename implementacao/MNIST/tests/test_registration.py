"""Regression: early REGISTER may be lost; retry without resetting READY state."""
import json
import logging
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

BASE=Path(__file__).resolve().parents[1]
for folder in [BASE/'client_code', BASE/'server']:
    sys.path.insert(0,str(folder))
from mnist_client import MNISTClient
from mnist_server import MNISTServer
from mininetfed.core.dto.client_info import ClientInfo
from mininetfed.core.dto.client_state import ClientState
from mininetfed.core.nodes.fed_client import FedClient
from mininetfed.core.nodes.fed_node import FedTopics


def test_registration_retries_after_lost_first_message():
    client=MNISTClient();client.client_id='client0'
    client.client_info=ClientInfo('client0')
    client.logger=client.spnfl_logger=logging.getLogger('test_registration')
    calls=[]
    def publish(topic,payload):
        calls.append(topic)
        if calls.count(FedTopics.CLIENT_REGISTER)==2:
            client.on_client_accepted(SimpleNamespace(payload=json.dumps({'client_id':'client0','accepted':True}).encode()))
    def wait(timeout):
        return client.registration_accepted.is_set()
    def sleep(seconds):
        client.stop=True
    with patch.object(client,'start_communication_loop'), patch.object(client,'stop_communication_loop') as stopped, patch.object(client,'wait_until_connected',return_value=True), patch.object(client,'publish_to',side_effect=publish), patch.object(client.registration_accepted,'wait',side_effect=wait), patch.object(FedClient,'on_client_accepted'), patch('mnist_client.time.sleep',side_effect=sleep):
        client.run()
    assert calls.count(FedTopics.CLIENT_REGISTER)==2
    assert client.registration_accepted.is_set()
    stopped.assert_called_once()


def test_duplicate_registration_preserves_ready_state():
    server=MNISTServer();state=ClientState('client0')
    server.fed_clients['client0']=state
    message=SimpleNamespace(payload=ClientInfo('client0').to_json().encode())
    with patch.object(server,'publish_to') as published:
        server.on_client_register(message)
    assert server.fed_clients['client0'] is state
    topic,payload=published.call_args.args
    assert topic==FedTopics.CLIENT_ACCEPTED
    assert json.loads(payload)=={'client_id':'client0','accepted':True}
