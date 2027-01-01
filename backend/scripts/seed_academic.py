"""python -m scripts.seed_academic --year 2026 --history 10"""
import argparse
import json

from app.db.session import SessionLocal, engine
from app.services.academic_catalog_service import merge_promotion, populate_catalog


def main():
    parser = argparse.ArgumentParser(description='Completer les promotions et formations L1 a M2 sans doublons')
    parser.add_argument('--year', type=int)
    parser.add_argument('--history', type=int, default=10)
    parser.add_argument('--merge-promotion', type=int, nargs=2, metavar=('SOURCE', 'DESTINATION'))
    args = parser.parse_args()
    with SessionLocal() as db:
        result = populate_catalog(db, args.year, args.history)
        if args.merge_promotion:
            result['inscriptions_rattachees'] = merge_promotion(db, *args.merge_promotion)
        db.commit()
        print(json.dumps(result, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    finally:
        engine.dispose()
