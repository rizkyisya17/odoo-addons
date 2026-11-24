def migrate(cr, version):
    from odoo import api, SUPERUSER_ID

    env = api.Environment(cr, SUPERUSER_ID, {})
    for name in ('menu_settings', 'menu_chat', 'menu_root', 'chat_action', 'settings_action'):
        record = env.ref('scrum_prompt.' + name, raise_if_not_found=False)
        if record:
            record.unlink()
