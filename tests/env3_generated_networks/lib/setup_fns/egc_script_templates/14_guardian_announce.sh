{% extends "13_guardian_ceremony.sh" %}

{% block body %}
{{ super() }}
# TODO allow for multiple devices here
await_file 'private/records/verified/1_config/4_devices/device_1.json'
{% endblock %}
