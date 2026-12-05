{% extends "07_sub_verify.sh" %}

{% block body %}
{{ super() }}
# wait for admin to advance phase
egc phase await --phase config_ceremony_round1
egc phase get
{% endblock %}

{% block report %}
egc election events
{% endblock %}
