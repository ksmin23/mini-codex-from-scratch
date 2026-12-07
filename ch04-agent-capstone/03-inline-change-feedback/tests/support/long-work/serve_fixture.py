"""Offline integration server with deterministic process-restart boundaries."""
import argparse
from pathlib import Path
import sys

from mini_codex_backend import server
from mini_codex_backend.service import Service


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('home', type=Path)
    parser.add_argument('boundary', choices=('none', 'child', 'prepared', 'unknown'))
    args = parser.parse_args()

    class IntegrationFixture(Service):
        def work_delegation(self, root, resume=False):
            if args.boundary == 'child' and not resume:
                child = self.get_run(root.delegation['child_run_id'])
                try:
                    self.delegation_dispatch(root, child, root.delegation['child_intent_id'])
                finally:
                    with self.changed:
                        self.delegation_workers.discard(root.id)
                return
            return super().work_delegation(root, resume)

        def work(self, run):
            if run.goal_id and run.source == 'user_continue' and args.boundary in ('prepared', 'unknown'):
                if args.boundary == 'unknown':
                    sid, _, _ = self.goal_input(run)
                    self.update(run, session_id=sid, submission_state='submitting', status='unknown')
                return
            return super().work(run)

    # Use the normal HTTP and restore paths. This launcher has no live mode.
    config = Path(__file__).resolve().parents[3] / 'tests/e2e/fixtures/mcp.toml'
    server.Service = IntegrationFixture
    sys.argv = [sys.argv[0], '--fixture', '--config', str(config), '--sqlite-home', str(args.home.resolve())]
    server.main()


if __name__ == '__main__':
    main()
