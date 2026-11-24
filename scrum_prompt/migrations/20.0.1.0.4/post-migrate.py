from odoo import api, SUPERUSER_ID
from odoo.addons.scrum_prompt.hooks import configure_parameters


def migrate(cr, version):
    configure_parameters(api.Environment(cr, SUPERUSER_ID, {}), repair_paths=True)
