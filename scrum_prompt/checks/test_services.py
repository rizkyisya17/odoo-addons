"""Offline service contract tests; deliberately do not import the Odoo addon."""
import ast
from contextlib import nullcontext
import importlib.util
import json
import socket
import ssl
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]


def load(name):
    package_name = 'scrum_services_test'
    if package_name not in sys.modules:
        package = types.ModuleType(package_name)
        package.__path__ = [str(ROOT / 'services')]
        sys.modules[package_name] = package
    spec = importlib.util.spec_from_file_location(package_name + '.' + name, ROOT / 'services' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


context = load('context')
ai = load('ai')
analyst = load('analyst')
runtime = load('runtime')


def load_hooks():
    package = types.ModuleType('scrum_offline')
    package.__path__ = [str(ROOT)]
    with patch.dict(sys.modules, {'scrum_offline': package}):
        spec = importlib.util.spec_from_file_location('scrum_offline.hooks', ROOT / 'hooks.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    return module


hooks = load_hooks()


class ServiceTests(unittest.TestCase):
    def test_missing_ai_settings_prevents_provider_request(self):
        complete = {'base_url': 'https://example.com/v1', 'api_key': 'test-key', 'model': 'configured-model'}
        for key in complete:
            values = dict(complete, **{key: ' '})
            with self.subTest(key=key), patch.object(ai.urllib.request, 'build_opener') as opener:
                with self.assertRaisesRegex(ValueError, 'Settings'):
                    ai.complete(values, [{'role': 'user', 'content': '/scrum task'}], '')
                opener.assert_not_called()

    def test_bootstrap_preserves_settings_and_does_not_define_paths_or_credentials(self):
        values = {'scrum_prompt.api_key': 'stored-key', 'scrum_prompt.model': 'configured-model',
                  'scrum_prompt.base_url': 'https://example.com/v1'}
        original = dict(values)
        class Params:
            def sudo(self): return self
            def get_str(self, key, default=''): return values.get(key, default)
            def set_str(self, key, value): values[key] = value
        hooks.configure_parameters({'ir.config_parameter': Params()}, repair_paths=True)
        for key, value in original.items():
            self.assertEqual(values[key], value)
        self.assertFalse(any('note_path' in key or 'addons_paths' in key for key in values))
        self.assertEqual(values['scrum_prompt.analyst_reasoning_effort'], 'provider')

    def task(self, **changes):
        values = dict(title='Approval diskon', project='Odoo', description='Inherit sale.order; validasi action_confirm.',
                      assignees=['dev@example.com'], tags=[], deadline=None)
        values.update(changes)
        return values

    def test_prefix_boundary_and_case(self):
        for value in ('/scrum', '/scrum analisa', '/scrum\nassign ke Dev'):
            self.assertTrue(context.has_command(value))
        for value in ('/scrummy', ' /scrum task', '/SCRUM task', 'task /scrum', '', None):
            self.assertFalse(context.has_command(value))

    def test_analyst_command_is_explicit(self):
        self.assertTrue(context.has_command('/analyst gaji employee'))
        self.assertEqual(context.command_name('/analyst\nalur gaji'), 'analyst')
        self.assertEqual(context.command_name('/scrum task'), 'scrum')
        for value in ('/analysts', '/ANALYST', ' /analyst', '/analyst-task'):
            self.assertFalse(context.has_command(value))

    def test_scrumpt_is_canonical_task_command(self):
        for command in ('/scrum task', '/scrumpt task', '/scrumpt\nCreate a task'):
            self.assertEqual(context.command_name(command), 'scrum')
        for command in ('/scrumpts task', '/scrumpt-task', ' /scrumpt task'):
            self.assertFalse(context.has_command(command))

    def test_language_follows_latest_meaningful_prompt(self):
        history = [{'role': 'user', 'content': '/scrumpt Please add a field and assign to Mitchell Admin'}]
        self.assertEqual(context.conversation_language(history), 'en')
        history.append({'role': 'user', 'content': '/scrumpt Mitchell Admin'})
        self.assertEqual(context.conversation_language(history), 'en')
        history.append({'role': 'user', 'content': '/analyst Jelaskan dari mana nilai gaji ini'})
        self.assertEqual(context.conversation_language(history), 'id')
        history.append({'role': 'user', 'content': '/analyst Where is the salary entered?'})
        self.assertEqual(context.conversation_language(history), 'en')

    def test_both_ai_modes_receive_matching_output_language(self):
        for prompt, target in (('/scrumpt Create a task for approval', 'English'),
                               ('/scrum Buatkan task untuk persetujuan ini', 'Indonesian')):
            with patch.object(ai, '_request_json', return_value={'tasks': [self.task()]}) as request:
                ai.complete({}, [{'role': 'user', 'content': prompt}], '')
            self.assertIn('OUTPUT LANGUAGE: ' + target, request.call_args.args[2])
        for prompt, target in (('/analyst Explain the approval flow', 'English'),
                               ('/analyst Jelaskan alur persetujuan ini', 'Indonesian')):
            with patch.object(ai, '_request_json', return_value={'in_scope': False}) as request:
                ai.complete_analysis({}, [{'role': 'user', 'content': prompt}], '')
            self.assertIn('OUTPUT LANGUAGE: ' + target, request.call_args.args[2])
        result = ai.validate_result({'tasks': [self.task(assignees=[])]}, language='en')
        self.assertIn('Who should this task be assigned to?', result['question'])


    def test_names_do_not_expand_sql_wildcards(self):
        self.assertEqual(context.literal_pattern('dev_team%'), r'dev\_team\%')

    def test_missing_assignee_requests_clarification(self):
        result = ai.validate_result({'tasks': [self.task(assignees=[])]})
        self.assertTrue(result['question'])
        self.assertEqual(result['tasks'], [])

    def test_question_never_creates_tasks(self):
        result = ai.validate_result({'question': 'Siapa assignee?', 'tasks': [self.task()]})
        self.assertEqual(result['tasks'], [])

    def test_invalid_provider_payloads(self):
        for value in ([], {'tasks': []}, {'tasks': [self.task(deadline='2026-02-30')]},
                      {'tasks': [self.task(deadline='20261023')]},
                      {'tasks': [self.task(tags='Sales')]}, {'tasks': [self.task(title='')]}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                ai.validate_result(value)

    def test_valid_task_contract(self):
        result = ai.validate_result({'tasks': [self.task(deadline='2026-11-15', tags=['Sales', 'Sales'])]})
        self.assertEqual(result['tasks'][0]['tags'], ['Sales'])
        self.assertEqual(result['tasks'][0]['deadline'], '2026-11-15')

    def test_context_reads_addons_but_ignores_config(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            addon = root / 'sale_custom'
            (addon / 'models').mkdir(parents=True)
            (addon / '__manifest__.py').write_text(repr({'name': 'Sales', 'depends': ['sale']}), encoding='utf-8')
            (addon / 'models' / 'sale.py').write_text('class SaleOrder: pass', encoding='utf-8')
            (addon / 'odoo.conf').write_text('password=DO_NOT_SEND', encoding='utf-8')
            (root / 'NoteAI.txt').write_text('secret=DO_NOT_SEND', encoding='utf-8')
            result = context.source_context(folder, 'sale Sales')
            self.assertIn('SaleOrder', result)
            self.assertNotIn('DO_NOT_SEND', result)
            self.assertLess(len(result), 33000)

    def test_context_limit_with_large_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for n in range(7):
                addon = root / ('sale_%s' % n)
                (addon / 'models').mkdir(parents=True)
                (addon / '__manifest__.py').write_text("{'name':'sale'}", encoding='utf-8')
                for index in range(5):
                    (addon / 'models' / ('sale_%s.py' % index)).write_text('x' * 10000, encoding='utf-8')
            self.assertLess(len(context.source_context(folder, 'sale')), 33500)

    def test_api_request_and_parse(self):
        payload = {'choices': [{'message': {'content': json.dumps({'tasks': [self.task()]})}}]}
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, maximum): return json.dumps(payload).encode()
        class Opener:
            def open(self, request, timeout):
                self.request = request
                self.timeout = timeout
                return Response()
        opener = Opener()
        with patch.object(ai.urllib.request, 'build_opener', return_value=opener):
            result = ai.complete({'base_url': 'https://example.com', 'model': 'test', 'api_key': 'test-secret'},
                                 [{'role': 'user', 'content': '/scrum task'}], 'sources', 'rules')
        self.assertEqual(opener.request.full_url, 'https://example.com/v1/chat/completions')
        self.assertEqual(opener.timeout, 90)
        self.assertNotIn('reasoning_effort', json.loads(opener.request.data))
        self.assertNotIn('test-secret', opener.request.data.decode())
        self.assertEqual(len(result['tasks']), 1)

    def test_insecure_remote_provider_rejected(self):
        with self.assertRaises(ValueError):
            ai.complete({'base_url': 'http://remote.example.com', 'api_key': 'test-key', 'model': 'test'}, [], '', '')


    def test_parameter_calls_exist_in_local_odoo20_source(self):
        repository = next((p for p in ROOT.parents if (p / 'odoo-bin').is_file()), ROOT)
        source = repository / 'odoo/addons/base/models/ir_config_parameter.py'
        if not source.is_file():
            self.skipTest('Local Odoo source not available')
        tree = ast.parse(source.read_text(encoding='utf-8'))
        methods = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
        used = set()
        for filename in ('hooks.py', 'models/session.py'):
            tree = ast.parse((ROOT / filename).read_text(encoding='utf-8'))
            used.update(node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)
                        and isinstance(node.value, ast.Name) and node.value.id == 'params')
        self.assertTrue({'get_str', 'set_str'} <= used)
        self.assertFalse(used - methods, 'Parameter methods missing from local Odoo source: %s' % (used - methods))

    def test_analyst_finds_middle_of_source_and_installed_addons_only(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ('hr', 'uninstalled_payroll'):
                addon = root / name
                (addon / 'models').mkdir(parents=True)
                (addon / '__manifest__.py').write_text(repr({'name': name}), encoding='utf-8')
                (addon / 'models/hr_version.py').write_text('\n' * 400 + "class Version:\n    _name = 'hr.version'\n    wage = fields.Monetary('Wage')\n    def _get_contract_wage(self):\n        return self.wage\n", encoding='utf-8')
            (root / 'hr/views').mkdir()
            (root / 'hr/views/hr_version_views.xml').write_text('<odoo><menuitem id="menu_salary" name="Salary"/><field name="wage" groups="hr.group_hr_user"/></odoo>', encoding='utf-8')
            (root / 'hr/odoo.conf').write_text('api_key=DO_NOT_SEND', encoding='utf-8')
            with patch.object(analyst, 'file_history', return_value=''):
                result = analyst.build_evidence(folder, '/analyst Field gaji employee ditentukan dari mana?', ['hr'])
            self.assertTrue(result['has_evidence'])
            self.assertIn("wage = fields.Monetary", result['text'])
            self.assertIn('403:', result['text'])
            self.assertIn('menu_salary', result['text'])
            self.assertIn('hr.version', result['models'])
            self.assertNotIn('uninstalled_payroll', result['text'])
            self.assertNotIn('DO_NOT_SEND', result['text'])
            self.assertIn('Tidak tersedia', result['text'])

    def test_analyst_unknown_subject_has_no_evidence(self):
        with tempfile.TemporaryDirectory() as folder:
            result = analyst.build_evidence(folder, '/analyst cuaca planet mars', [])
        self.assertFalse(result['has_evidence'])

    def test_ui_example_is_not_evidence_of_an_installed_hr_field(self):
        with tempfile.TemporaryDirectory() as folder:
            addon = Path(folder) / 'scrum_prompt'
            (addon / 'views').mkdir(parents=True)
            (addon / '__manifest__.py').write_text("{'name':'Scrum Prompt'}", encoding='utf-8')
            (addon / 'views/chat.xml').write_text('<div>gaji employee wage salary</div>', encoding='utf-8')
            result = analyst.build_evidence(folder, '/analyst gaji employee', ['scrum_prompt'])
        self.assertFalse(result['has_evidence'])

    def test_analyst_new_unrelated_topic_does_not_reuse_previous_scope(self):
        self.assertFalse(analyst.subject_matches('/analyst cuaca planet mars', 'hr.employee wage salary'))
        self.assertTrue(analyst.subject_matches('/analyst dari mana gaji employee?', 'hr.employee wage salary'))

    def test_analysis_history_budget_keeps_latest_question(self):
        history = [{'role': 'user', 'content': '/analyst gaji ' + 'x' * 20000},
                   {'role': 'assistant', 'content': 'y' * 28000},
                   {'role': 'user', 'content': '/analyst lalu kondisi readonly?'}]
        result = ai.compact_history(history)
        self.assertLessEqual(sum(len(m['content']) for m in result), 12000)
        self.assertEqual(result[-1], history[-1])
        self.assertEqual(result[0]['role'], 'user')

    def test_metadata_stays_valid_json_under_budget(self):
        snapshot = {'company': 'Test', 'business_record_values': 'Not read',
                    'models': [{'model': 'hr.employee', 'fields': [{'name': 'wage', 'string': 'Wage'}] * 200}],
                    'visible_menus': [{'path': 'Employees', 'domain': 'x' * 2000}] * 100}
        result = analyst.compact_metadata(snapshot)
        self.assertLessEqual(len(result), 8000)
        parsed = json.loads(result)
        self.assertTrue(parsed['truncated'])
        self.assertTrue(parsed['models'])
        self.assertTrue(parsed['visible_menus'])

    def test_network_errors_have_distinct_safe_messages(self):
        cases = [(TimeoutError(), '90 detik'), (socket.gaierror(), 'DNS'),
                 (ssl.SSLCertVerificationError(), 'Sertifikat'),
                 (ConnectionRefusedError(), 'ditolak'), (ConnectionResetError(), 'terputus')]
        for reason, expected in cases:
            with self.subTest(reason=type(reason).__name__), self.assertRaisesRegex(ValueError, expected):
                ai._raise_network_error(reason, 90)

    def test_analyst_request_uses_selected_effort_and_bounded_payload(self):
        result = {'in_scope': False}
        with patch.object(ai, '_request_json', return_value=result) as request:
            ai.complete_analysis({'model': 'configured-model'},
                                 [{'role': 'user', 'content': '/analyst wage'}], 'x' * 100000, 'y' * 10000)
        args, kwargs = request.call_args
        self.assertLess(len(args[2]), 45000)
        self.assertTrue(kwargs['analyst'])
        self.assertEqual(kwargs['max_tokens'], 6000)

        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, maximum):
                return json.dumps({'choices': [{'message': {'content': '{"in_scope":false}'}, 'finish_reason': 'stop'}]}).encode()
        class Opener:
            def open(self, request, timeout):
                self.payload = json.loads(request.data)
                self.timeout = timeout
                return Response()
        opener = Opener()
        with patch.object(ai.urllib.request, 'build_opener', return_value=opener):
            ai.complete_analysis({'base_url': 'https://example.com', 'api_key': 'test-key', 'model': 'configured-model', 'ai_timeout': '120', 'analyst_reasoning_effort': 'low'}, [], 'source', 'rules')
        self.assertEqual(opener.payload['reasoning_effort'], 'low')
        self.assertEqual(opener.timeout, 120)
        with patch.object(ai.urllib.request, 'build_opener', return_value=opener):
            ai.complete_analysis({'base_url': 'https://example.com', 'api_key': 'test-key', 'model': 'configured-model', 'analyst_reasoning_effort': 'provider'}, [], 'source', 'rules')
        self.assertNotIn('reasoning_effort', opener.payload)

    def test_token_limit_reports_incomplete_output(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def read(self, maximum):
                return json.dumps({'choices': [{'message': {'content': ''}, 'finish_reason': 'length'}]}).encode()
        opener = unittest.mock.Mock()
        opener.open.return_value = Response()
        with patch.object(ai.urllib.request, 'build_opener', return_value=opener), self.assertRaisesRegex(ValueError, 'batas token'):
            ai.complete_analysis({'base_url': 'https://example.com', 'api_key': 'test-key', 'model': 'test'}, [], 'source', 'rules')

    def test_analyst_dispatch_executes_no_task_path(self):
        # Execute the actual dispatch method with isolated runtime collaborators,
        # so the read-only invariant is testable without a running Odoo database.
        tree = ast.parse((ROOT / 'models/session.py').read_text(encoding='utf-8'))
        method = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == '_reply')
        namespace = {'json': json, 'command_name': context.command_name, 'conversation_language': context.conversation_language, 'UserError': ValueError,
                     
                     'source_context': unittest.mock.Mock(), 'ai': unittest.mock.Mock()}
        exec(compile(ast.Module(body=[method], type_ignores=[]), str(ROOT / 'models/session.py'), 'exec'), namespace)
        class Params:
            def sudo(self): return self
            def get_str(self, key, default=''): return default
        class Env:
            cr = types.SimpleNamespace(execute=unittest.mock.Mock())
            def __getitem__(self, key):
                if key != 'ir.config_parameter':
                    raise AssertionError('Unexpected model access: ' + key)
                return Params()
        expected = {'message': 'Analisa saja', 'mode': 'analyst', 'tasks': []}
        session = types.SimpleNamespace(
            ensure_one=unittest.mock.Mock(), env=Env(), id=1, invalidate_recordset=unittest.mock.Mock(),
            last_request_id=None, last_result=None,
            messages=json.dumps([{'role': 'user', 'content': '/scrum task'}, {'role': 'assistant', 'content': 'Assignee?'}]),
            _analyse=unittest.mock.Mock(return_value=expected),
            _source_configuration=unittest.mock.Mock(return_value={'paths': '', 'installed': [], 'module_paths': {}}),
            _create_tasks=unittest.mock.Mock(side_effect=AssertionError('Analyst must not create tasks')),
            write=unittest.mock.Mock(),
        )
        session.sudo = lambda: session
        result = namespace['_reply'](session, '/analyst gaji employee', 'request-analyst')
        self.assertEqual(result, expected)
        session._create_tasks.assert_not_called()
        namespace['ai'].complete.assert_not_called()
        namespace['source_context'].assert_not_called()
        self.assertEqual(session._analyse.call_args.args[1], [{'role': 'user', 'content': '/analyst gaji employee'}])
        self.assertEqual(set(session.write.call_args.args[0]), {'messages', 'last_request_id', 'last_result'})
        # The alias must reach the same task creation branch as /scrum.
        session._analyse.reset_mock()
        expected_task = {'message': '1 developer task created successfully.', 'tasks': [{'id': 42}]}
        session._create_tasks = unittest.mock.Mock(return_value=expected_task)
        session.env.cr.savepoint = nullcontext
        namespace['ai'].complete.return_value = {'question': '', 'tasks': [self.task()]}
        response = namespace['_reply'](session, '/scrumpt Create a developer task', 'request-alias')
        self.assertEqual(response['tasks'][0]['id'], 42)
        session._create_tasks.assert_called_once()
        session._analyse.assert_not_called()


    def test_runtime_detection_includes_active_custom_addons_only(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            standard = root / 'addons'
            custom = root / 'client_modules'
            locations = {}
            for parent, name in ((standard, 'hr'), (custom, 'client_hr'), (custom, 'not_installed')):
                addon = parent / name
                addon.mkdir(parents=True)
                (addon / '__manifest__.py').write_text(repr({'name': name}), encoding='utf-8')
                locations[name] = str(addon)
            result = runtime.resolve_sources(['hr', 'client_hr'], [str(standard), str(custom)], locations.get)
            self.assertEqual(result['installed'], ['client_hr', 'hr'])
            self.assertIn(str(custom), result['paths'].splitlines())
            self.assertNotIn('not_installed', result['summary'])
            self.assertEqual(result['module_paths']['client_hr'], locations['client_hr'])

    def test_manual_context_cannot_switch_to_a_shadow_copy(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            active, shadow = root / 'active', root / 'shadow'
            for parent, marker in ((active, 'ACTIVE_WAGE'), (shadow, 'SHADOW_WAGE')):
                addon = parent / 'hr'
                (addon / 'models').mkdir(parents=True)
                (addon / '__manifest__.py').write_text("{'name':'Employee wage'}", encoding='utf-8')
                (addon / 'models/hr_version.py').write_text('wage = ' + repr(marker), encoding='utf-8')
            result = runtime.resolve_sources(['hr'], [str(shadow), str(active)], lambda name: str(active / name))
            self.assertEqual(result['module_paths']['hr'], str(active / 'hr'))
            module_paths = {'hr': str(active / 'hr')}
            context_text = context.source_context(str(shadow) + '\n' + str(active), 'hr wage',
                                                  installed=['hr'], module_paths=module_paths)
            self.assertIn('ACTIVE_WAGE', context_text)
            self.assertNotIn('SHADOW_WAGE', context_text)
            with patch.object(analyst, 'file_history', return_value=''):
                evidence = analyst.build_evidence(str(shadow) + '\n' + str(active), '/analyst wage', ['hr'], module_paths=module_paths)
            self.assertIn('ACTIVE_WAGE', evidence['text'])
            self.assertNotIn('SHADOW_WAGE', evidence['text'])

    def test_runtime_picks_up_a_newly_installed_addon_without_fixed_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            parent = Path(folder) / 'external_modules'
            addon = parent / 'new_custom'
            addon.mkdir(parents=True)
            (addon / '__manifest__.py').touch()
            before = runtime.resolve_sources([], [], lambda name: str(parent / name))
            after = runtime.resolve_sources(['new_custom'], [], lambda name: str(parent / name))
            self.assertEqual(before['installed'], [])
            self.assertEqual(after['installed'], ['new_custom'])
            self.assertEqual(after['paths'], str(parent))

    def test_analyst_validates_real_file_and_line(self):
        result = analyst.validate_analysis({'in_scope': True, 'analysis': 'Field "Wage" pada model hr.version diisi manual.',
            'sources': [{'path': 'hr/models/hr_version.py', 'line': 180}]}, {'hr/models/hr_version.py': [180, 181]})
        self.assertEqual(result['tasks'], [])
        self.assertEqual(result['mode'], 'analyst')
        self.assertEqual(result['message'], 'Field "Wage" pada model hr.version diisi manual.')
        self.assertEqual(result['sources'], [{'path': 'hr/models/hr_version.py', 'line': 180}])

    def test_analyst_out_of_scope_returns_exact_unavailable(self):
        self.assertEqual(analyst.validate_analysis({'in_scope': False}, {})['message'], 'Unavailable')

    def test_analyst_never_accepts_task_payload(self):
        with self.assertRaises(ValueError):
            analyst.validate_analysis({'in_scope': True, 'tasks': [self.task()]}, {})

    def test_analyst_rejects_invented_citations(self):
        for sources in ([], [{'path': 'other/server.py', 'line': 2}], [{'path': 'hr/models/hr_version.py', 'line': 999}]):
            result = analyst.validate_analysis({'in_scope': True, 'analysis': 'Claim', 'sources': sources}, {'hr/models/hr_version.py': [180]})
            self.assertEqual(result['message'], 'Unavailable')


if __name__ == '__main__':
    unittest.main()
