{% extends "16_guardian_voting.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase results_decrypt
# TODO write this
egc phase await --phase verify
{% endblock %}
