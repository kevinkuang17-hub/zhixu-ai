import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class WsiProductionVerifierTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "ops" / "verify-wsi-production.sh").read_text(encoding="utf-8")

    def test_verifier_checks_web_worker_mysql_and_public_https(self):
        for token in (
            "check_healthy zhixu-mysql",
            "check_healthy zhixu-ai",
            "check_healthy zhixu-wsi-worker",
            "SELECT VERSION(), COUNT(*)",
            "0x7A686978755F776562736974655F636170747572655F746172676574",
            "0x7A686978755F776562736974655F636170747572655F6A6F62",
            "0x7A686978755F776562736974655F636170747572655F70616765",
            "Website Intelligence worker started",
            "$PUBLIC_URL/healthz",
        ):
            self.assertIn(token, self.source)

    def test_verifier_rejects_public_mysql_port_and_requires_mysql_8(self):
        self.assertIn('[[ "$MYSQL_VERSION" == 8.* ]]', self.source)
        self.assertIn('docker inspect --format \'{{json .NetworkSettings.Ports}}\' zhixu-mysql', self.source)
        self.assertIn('assert not bindings', self.source)

    def test_deploy_workflow_rejects_stale_vps_entrypoint_before_deploy(self):
        workflow = (ROOT / ".github" / "workflows" / "ci-cd.yml").read_text(encoding="utf-8")
        guard = workflow.index("Verify VPS deploy entrypoint matches this release")
        deploy = workflow.index("Deploy without deployment backups (temporary operator-approved mode)")
        self.assertLess(guard, deploy)
        self.assertIn('item.name.removeprefix("./") == "ops/zhixu-deploy-root.sh"', workflow)
        self.assertIn('hashlib.sha256(stream.read()).hexdigest()', workflow)
        self.assertIn("sha256sum /usr/local/sbin/zhixu-deploy", workflow)
        self.assertIn("Deployment was not started", workflow)
        self.assertNotIn("Deploy with backup and automatic rollback", workflow)

    def test_verifier_is_read_only_and_does_not_deploy_or_migrate(self):
        for forbidden in (
            "docker compose up",
            "docker compose down",
            "docker compose restart",
            "zhixu-deploy-root.sh",
            "ops/migrations/",
            "docker exec -i",
        ):
            self.assertNotIn(forbidden, self.source)
        self.assertIn("never deploys", self.source)
        self.assertIn("temporary no-backup mode is active", self.source)
        self.assertNotIn("systemctl is-active --quiet zhixu-backup.timer", self.source)


if __name__ == "__main__":
    unittest.main()
