{% extends "13_sub_ceremony.sh" %}

{% block body %}
{{ super() }}
# announce encryption device/polling place details
egc device announce
{% endblock %}
