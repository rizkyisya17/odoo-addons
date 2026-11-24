from odoo import api, SUPERUSER_ID
from odoo.addons.scrum_prompt.hooks import configure_parameters


def migrate(cr, version):
    # Preserve existing provider credentials; only seed missing feature options.
    configure_parameters(api.Environment(cr, SUPERUSER_ID, {}))
