{% extends "16_device_voting.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase verify
{% endblock %}
