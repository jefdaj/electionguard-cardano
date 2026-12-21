{% extends "16_guardian_voting.sh" %}

{% block body %}
{{ super() }}
# wait until guardian has posted the tally
egc phase await --phase results_decrypt_shares
timeout 900 egc records await

# now we should be ready to post shares of everything at once
egc tally   announce-share
egc spoiled announce-shares
egc records post --all

# guardian's job is done now, except verification
egc phase await --phase verify
{% endblock %}
