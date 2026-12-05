{% extends "10_admin_addsubs.sh" %}

{% block body %}
{{ super() }}
# TODO wait for device announce before officially ending the onboarding phase?
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private/records/verified -name 'device1.json' && echo "device announced" || echo "device NOT announced"
{% endblock %}
