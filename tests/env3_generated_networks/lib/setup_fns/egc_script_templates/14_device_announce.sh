{% extends "12_sub_summary.sh" %}

{% block body %}
{{ super() }}
# announce encryption device/polling place details
# TODO should it be codified when exactly this happens? anywhere before voting seems fine
egc device announce
{% endblock %}
