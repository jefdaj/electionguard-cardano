{% extends "10_admin_addsubs.sh" %}

{% block body %}
{{ super() }}
await_file 'private/records/verified/1_config/4_devices/device_1.json'
# TODO wait for device announce before officially ending the onboarding phase?
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
# find private/records/verified -name 'device*.json' && echo "device announced" || echo "device NOT announced"
{% endblock %}
