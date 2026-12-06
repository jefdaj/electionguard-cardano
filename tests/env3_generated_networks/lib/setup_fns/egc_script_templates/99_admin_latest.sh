{% extends "13_admin_ceremony.sh" %}

{% block body %}
{{ super() }}
egc phase advance --phase config_finalize
egc phase get

# TODO finalize config here too
{% endblock %}
