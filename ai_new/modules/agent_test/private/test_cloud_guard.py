"""D16 rewrite. List cloud providers and reject invalid endpoints when saving.

Assert only public routes and functions exported by the module's __init__.py. Avoid private implementation imports.
"""
from __future__ import annotations

import unittest

from _public_contract import PublicApiCase


class TestCloudGuardTest(PublicApiCase):
    def test_public_route_contract(self):
        self.assertSteps([('cloud.providers', {}, [('keys', ['items']), ('type', 'items', 'list')]), ('cloud.profile_save', {'id': 'd16-bad-endpoint', 'company': 'co-d16', 'provider': 'stub', 'endpoint': 'not-a-url', 'credentials': {'access_key': 'k'}, 'categories': ['knowledge'], 'caller': {'scope': 'global', 'role': 'admin', 'session': 'd16'}}, [('eq', 'ok', False), ('eq', 'code', 'bad_endpoint')]), ('cloud.profile_list', {}, [('keys', ['items', 'active'])])])

    def test_concurrent_public_reads(self):
        self.assertConcurrentRead('cloud.providers', {}, workers=4, rounds=4)

    def test_provider_meta_inner_contract(self):
        """cloud-provider-list 需求侧债务锁定：provider_meta 行固定 kind/transport/status/note。

        answers 旧形状 {id,name,fields} 与 how.io L41「类型及其通道与落地状态」及当前
        实现（_providers.provider_meta）冲突；该结构由本用例固定，需求侧改写 answers 后
        再评估是否需要显式 id/name/fields 映射。
        """
        out = self.call('cloud.providers', {})
        self.assertIsInstance(out, dict)
        items = out.get('items')
        self.assertIsInstance(items, list)
        self.assertTrue(items)
        kinds = set()
        for row in items:
            self.assertIsInstance(row, dict)
            for key in ('kind', 'transport', 'status', 'note'):
                self.assertIn(key, row, 'provider_meta 缺少 %s: %r' % (key, row))
            self.assertIsInstance(row['kind'], str)
            kinds.add(row['kind'])
        for expected in ('s3', 'webdav', 'fake', 'stub'):
            self.assertIn(expected, kinds)

    def test_save_unknown_provider_returns_bad_provider_400(self):
        """cloud-configure/cloud-profile-save 需求侧债务锁定：非法 provider 走 bad_provider/400。

        how.errors L42 已固化 bad_provider；保存路由不构造 provider 适配器，因此不产生
        provider_unknown，也没有 bad_profile。answers.Q.fail.codes 的旧码集合待需求侧改写。
        """
        out = self.call('cloud.profile_save', {
            'id': 'd16-bad-provider', 'company': 'co-d16', 'provider': 'not-a-kind',
            'endpoint': 'https://oss.example.com/backup', 'root_dir': 'team-a',
            'credentials': {'access_key': 'k'}, 'categories': ['knowledge'],
            'caller': {'scope': 'global', 'role': 'admin', 'session': 'd16'}})
        self.assertFalse(out['ok'], out)
        self.assertEqual(out['code'], 'bad_provider')
        self.assertEqual(out['status'], 400)


if __name__ == "__main__":
    unittest.main()
