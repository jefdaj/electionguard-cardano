{% extends "12_sub_summary.sh" %}

{% block body %}
{{ super() }}
# announce encryption device/polling place details
# TODO should it be codified when exactly this happens? any time during config seems ok
egc device announce
{% endblock %}
