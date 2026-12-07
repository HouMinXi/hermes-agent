"""A stored receipt drops tool output from turns before the current one.

The current turn's tool rows are replayed to the client at settlement, so they
stay verbatim. Earlier turns' tool output is a copy of rows the transcript
already keeps, and it is what makes a compressed receipt large.
"""
from session_rules.results import compact_result


def _transcript():
    return [
        {'role': 'user', 'content': 'earlier question'},
        {'role': 'assistant', 'content': 'earlier answer', 'tool_calls': [
            {'id': 't0', 'type': 'function', 'function': {'name': 'read_file', 'arguments': '{}'}}]},
        {'role': 'tool', 'tool_call_id': 't0', 'content': 'OLD_TOOL_OUTPUT'},
        {'role': 'user', 'content': 'current question'},
        {'role': 'assistant', 'content': '', 'tool_calls': [
            {'id': 't1', 'type': 'function', 'function': {'name': 'read_file', 'arguments': '{}'}}]},
        {'role': 'tool', 'tool_call_id': 't1', 'content': 'CURRENT_TOOL_OUTPUT'},
        {'role': 'assistant', 'content': 'current answer'},
    ]


def test_compressed_receipt_drops_tool_output_from_earlier_turns():
    stored = compact_result({'result': {
        'final_response': 'current answer', 'messages': _transcript(), '_compressed': True,
    }}, user_message='current question')['result']
    text = str(stored['messages'])
    assert 'OLD_TOOL_OUTPUT' not in text
    assert '(earlier tool output omitted)' in text
    assert 'CURRENT_TOOL_OUTPUT' in text
    assert stored['messages'][-1] == {'role': 'assistant', 'content': 'current answer'}


def test_a_second_compaction_keeps_the_current_turn_tool_output():
    first = compact_result({'result': {
        'final_response': 'current answer', 'messages': _transcript() + [
            {'role': 'user', 'content': 'Before finishing, verify.'},
            {'role': 'assistant', 'content': 'current answer'}],
    }}, user_message='current question')
    second = compact_result(first, user_message='current question')['result']
    assert 'CURRENT_TOOL_OUTPUT' in str(second['messages'])
    assert 'OLD_TOOL_OUTPUT' not in str(second['messages'])


def test_an_unmatched_boundary_keeps_the_current_turn_tool_output():
    stored = compact_result({'result': {
        'final_response': 'current answer', 'messages': [
            {'role': 'user', 'content': 'current question\n[Image attached at: /x.png]'},
            {'role': 'assistant', 'content': '', 'tool_calls': [{'id': 't1'}]},
            {'role': 'tool', 'tool_call_id': 't1', 'content': 'CURRENT_TOOL_OUTPUT'},
            {'role': 'user', 'content': 'Before finishing, verify.'},
            {'role': 'assistant', 'content': 'current answer'}],
        '_compressed': True,
    }}, user_message='current question')['result']
    assert 'CURRENT_TOOL_OUTPUT' in str(stored['messages'])


def test_turn_suffix_receipt_keeps_its_tool_output():
    current = _transcript()[3:]
    stored = compact_result({'result': {
        'final_response': 'current answer', 'messages': current, '_messages_are_turn_suffix': True,
    }}, user_message='current question')['result']
    assert stored['messages'] == current
