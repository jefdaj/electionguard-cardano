{% extends "12_sub_summary.sh" %}

{% block body %}
{{ super() }}
# Wait for the key ceremony to finish.
egc phase await --phase config_ceremony_done # automatic
egc phase await --phase config_finalize      # done by admin
{% endblock %}
