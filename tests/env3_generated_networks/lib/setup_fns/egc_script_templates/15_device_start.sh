{% extends "14_device_announce.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase voting
{% endblock %}
