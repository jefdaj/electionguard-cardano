{% extends "12_key_ceremony_admin.sh" %}

{% block body %}
{{ super() }}
egc phase advance --phase config_finalize
egc phase get

# TODO finalize config here too
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
