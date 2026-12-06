{% extends "12_sub_summary.sh" %}

{% block body %}
{{ super() }}
# Wait for guardians to complete the key ceremony.
egc phase await --phase config_ceremony_done
{% endblock %}
