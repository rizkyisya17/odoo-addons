{
    'name': 'Scrum Prompt',
    'version': '20.0.1.3.2',
    'summary': 'Analyse installed Odoo flows and translate requirements into developer tasks',
    'category': 'Services/Project',
    'license': 'LGPL-3',
    'depends': ['web', 'project'],
    'data': [
        'security/security.xml',
        'views/settings.xml',
        'views/chat.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'application': False,
    'installable': True,
}
