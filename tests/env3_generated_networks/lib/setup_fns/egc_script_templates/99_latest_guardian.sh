{% extends "14_key_ceremony_guardian.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase config_finalize
{% endblock %}

{% block report %}
egc election events
timeout 300 egc records await
find private -type f | sort
{% endblock %}
