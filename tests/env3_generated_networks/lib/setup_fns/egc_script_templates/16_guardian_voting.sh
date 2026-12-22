{% extends "15_guardian_start.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase results_tally
{% endblock %}
