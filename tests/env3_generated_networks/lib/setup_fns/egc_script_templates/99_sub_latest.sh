{% extends "13_sub_ceremony.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase config_finalize
{% endblock %}
