{% extends "16_verifier_voting.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase verify
{% endblock %}
