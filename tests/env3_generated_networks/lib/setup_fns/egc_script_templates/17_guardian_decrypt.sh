{% extends "16_guardian_voting.sh" %}

{% block body %}
{{ super() }}
egc phase await --phase results_decrypt

egc tally combine-shares
egc spoiled combine-shares

egc phase await --phase verify
{% endblock %}
