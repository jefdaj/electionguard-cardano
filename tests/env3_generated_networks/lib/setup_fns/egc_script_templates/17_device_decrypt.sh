{% extends "16_device_voting.sh" %}

{% block body %}
{{ super() }}
# device is done until verification
egc phase await --phase verify
{% endblock %}
