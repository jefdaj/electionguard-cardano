{% extends "13_guardian_ceremony.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase config_finalize
{% endblock %}
