{% extends "13_admin_ceremony.sh" %}

{% block body %}
{{ super() }}
await_file 'private/records/verified/1_config/4_devices/device_1.json'
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
# find private/records/verified -name 'device*.json' && echo "device announced" || echo "device NOT announced"
{% endblock %}
