# UCLA Dataverse homepage

| To change | Edit |
|---|---|
| Featured dataset cards | `features.yml` |
| Headline, panels, history text | `templates/custom-homepage.html.j2` |
| Colors and layout | `files/branding/custom-stylesheet.css` (homepage rules start with `#ucla-homepage`) |
| Top bar links (About, User Guide, Support), privacy link, publish reminder | `dataverse.branding.otherSettings` in `group_vars/staging.yml` and `prod.yml` |
| Staging notice | `dataverse.banner` in `group_vars/staging.yml` |

`tasks/dataverse-gui.yml` renders the template into the branding folder on the server and sets
`:HomePageCustomizationFile`.

**Adding a card.** Check the title, authors and summary against the DOI record, and that the dataset is published.
Write one full sentence. Add `access:` only if visitors need permission to get the files. Set `verified:`.
Cards link to the dataset on the same site, so staging never sends visitors to production.

**Preview:** `uv run python scripts/preview-homepage.py` (writes `/tmp/ucla-homepage.html`; no Dataverse needed,
so header, footer and dataset links are not live).

**Deploy:** `ansible-playbook -i <inventory> -e @group_vars/<env>.yml site.yml --tags gui`, or a normal configure.

**Test:** `uv run pytest tests/test_homepage.py`

## Not done

A "Recently published datasets" list was left out. A search sorted by date also returns records harvested from
Harvard, and separating them has not been tried on a running 6.13.1.
