# Open questions — Midden

> Unresolved decisions. Each is anchored with the `decision:` slug it will graduate to.

<!-- @anchor decision:export-git-remote -->
TODO(decision: which private repository receives the Export bundle and whether the commit is automated
from Midden or performed by a human; automating it means giving the bot process a write credential,
which conflicts with keeping the deployment credential-light; no leaning stated; affects only the
automated-export half of the deployment task — `/export` itself writes the bundle to disk and delivers
it in chat, and does not depend on this).
