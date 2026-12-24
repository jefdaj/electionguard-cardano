{% extends "14_guardian_announce.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase voting
{% endblock %}
