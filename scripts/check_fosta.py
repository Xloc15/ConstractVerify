"""Fosta configuration check. Network is opt-in; never print keys/responses."""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
import _dotenv

_dotenv.load()
from app.config import Settings
from app.platform.llm.providers.build import build_client, parse_chain
from app.platform.llm.providers.presets import PRESETS
from openai import OpenAI
from pydantic import BaseModel


class Ping(BaseModel):
    answer: str


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--list-models', action='store_true')
    mode.add_argument('--live', action='store_true')
    args = parser.parse_args()
    settings = Settings()
    entries = []
    for role in ('vision', 'text'):
        selected = [e for e in parse_chain(role, getattr(settings, f'{role}_llm'), settings.llm_env) if e.provider == 'fosta']
        if not selected:
            print(f'{role}: Fosta is not configured.')
            return 1
        for entry in selected:
            print(f'{role}: {entry.label}; key: {"present" if entry.api_key else "missing"}')
        entries.extend(selected)
    if any(e.missing() for e in entries):
        print('Fill FOSTA_API_KEY in .env (not .env.example), then run again.')
        return 1
    if not (args.live or args.list_models):
        print('Local configuration ready. No API request made; access/quality not yet verified.')
        return 0
    checked = set()
    for entry in entries:
        identity = (entry.model, entry.api_key, entry.base_url, entry.json_mode)
        if identity in checked:
            continue
        checked.add(identity)
        try:
            if args.list_models:
                with OpenAI(api_key=entry.api_key, base_url=entry.base_url or PRESETS['fosta'].base_url, timeout=30, max_retries=0) as client:
                    for model in client.models.list():
                        print(f'fosta:{model.id}')
            else:
                client = build_client(entry, timeout=60, max_retries=0)
                result = client.complete(prompt='Return JSON with answer equal to ok. Connection test only.', images=[], response_model=Ping)
                if result.answer.strip().lower() != 'ok':
                    print('Response parsed but did not match the test instruction.')
                    return 1
                print(f'{entry.label}: text JSON check passed (not a contract/image accuracy test).')
        except Exception as exc:
            print(f'Check failed: {type(exc).__name__}. Check endpoint, model access and quota.')
            return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
