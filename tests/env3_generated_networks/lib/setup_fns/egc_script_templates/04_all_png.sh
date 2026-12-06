{% extends "03_all_node.sh" %}

{% block body %}
{{ super() }}
# subscribe to election via qr code
QR_PATH='qrcodes/election.png'
await_file "$QR_PATH"
egc election subscribe --election-load-png "$QR_PATH"
{% endblock %}

{% block report %}
egc election events
{% endblock %}
