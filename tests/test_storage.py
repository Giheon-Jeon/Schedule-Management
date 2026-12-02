"""저장 · 불러오기 — 손상 복구 · 매일 백업 · 형식 검사 (임시 폴더에서만)"""
import os
import json
import unittest

from helpers import TODAY, TempDataCase, fresh, write
from widget import config as cfg, storage
from widget.schema import with_defaults, FALLBACK_COLOR


class DataSafetyTest(TempDataCase):
    def setUp(self):
        self.tmp = self.use_temp_data()

    def corrupt_files(self):
        return [n for n in os.listdir(self.tmp) if n.startswith("schedule.corrupt-")]

    def test_corrupt_file_recovers_from_latest_backup(self):
        old, good = fresh(), fresh()
        good["lists"] = [{"name": "최신 백업", "items": []}]
        write(os.path.join(cfg.BACKUP_DIR, "schedule-2026-01-01.json"), json.dumps(old))
        write(os.path.join(cfg.BACKUP_DIR, "schedule-2026-01-02.json"), json.dumps(good))
        write(cfg.DATA_FILE, '{ "items": ')                 # 깨진 파일
        data, notice = storage.load_data()
        self.assertEqual(data["lists"][0]["name"], "최신 백업")
        self.assertIn("2026-01-02", notice)
        self.assertEqual(len(self.corrupt_files()), 1)
        self.assertTrue(os.path.exists(cfg.LOG_FILE))

    def test_corrupt_file_without_backup_is_preserved(self):
        write(cfg.DATA_FILE, "not json")
        data, notice = storage.load_data()
        self.assertEqual(data["items"], {})
        self.assertIsNotNone(notice)
        with open(os.path.join(self.tmp, self.corrupt_files()[0]), encoding="utf-8") as f:
            self.assertEqual(f.read(), "not json")

    def test_daily_backup_and_prune(self):
        for i in range(20):
            write(os.path.join(cfg.BACKUP_DIR, f"schedule-2000-01-{i + 1:02d}.json"), "{}")
        storage.save_data(fresh())        # 파일이 없을 땐 백업할 것도 없음
        storage.save_data(fresh())        # 오늘 첫 백업 + 오래된 것 정리
        names = sorted(os.listdir(cfg.BACKUP_DIR))
        self.assertEqual(len(names), cfg.BACKUP_KEEP)
        self.assertIn(f"schedule-{TODAY:%Y-%m-%d}.json", names)

    def test_backup_once_per_day(self):
        storage.save_data(fresh())
        storage.save_data(fresh())
        first = fresh()
        first["lists"] = [{"name": "나중 변경", "items": []}]
        storage.save_data(first)
        with open(os.path.join(cfg.BACKUP_DIR, f"schedule-{TODAY:%Y-%m-%d}.json"),
                  encoding="utf-8") as f:
            self.assertEqual(json.load(f)["lists"], [])      # 그날 처음 상태가 유지됨

    def test_wrong_shape_loads_with_defaults(self):
        write(cfg.DATA_FILE, json.dumps({"items": [], "categories": "x", "window": 3}))
        data, notice = storage.load_data()
        self.assertIsNone(notice)
        self.assertEqual((data["items"], data["window"]), ({}, {}))
        self.assertTrue(data["categories"])


class SchemaTest(unittest.TestCase):
    """손으로 고친 파일 · 다른 버전 데이터의 틀린 값은 걸러 냄 (그리다 죽지 않게)"""

    def test_filters_bad_values(self):
        d = with_defaults({
            "categories": [{"name": "공부", "color": "red; x"}, {"name": ""}, "x", {"color": "#fff"}],
            "items": {"2026-01-05": [{"text": 5, "category": 3}, "x"], "2026-01-06": "x"},
            "lists": [{"name": "A", "color": "#123456", "items": "x"}, {"items": []}],
            "recurring": [{"id": "r", "text": "t", "category": "c", "start": "2026-01-05",
                           "weekdays": [0, 9, "x"], "skip": [1, "2026-01-05"]},
                          {"id": "r2", "text": "t", "category": "c", "start": "x",
                           "weekdays": []}],
            "section_order": ["a", 1], "window": [],
        })
        self.assertEqual(d["categories"], [{"name": "공부", "color": FALLBACK_COLOR}])
        self.assertEqual(d["items"], {"2026-01-05": [{"text": "", "category": None}]})
        self.assertEqual(d["lists"], [{"name": "A", "color": "#123456", "items": []}])
        self.assertEqual([(r["id"], r["weekdays"], r["skip"]) for r in d["recurring"]],
                         [("r", [0], ["2026-01-05"])])
        self.assertEqual((d["section_order"], d["day_sections"], d["window"]), (["a"], [], {}))

    def test_not_a_dict(self):
        self.assertEqual(with_defaults([])["items"], {})

    def test_good_data_unchanged(self):
        d = fresh()
        d["items"]["2026-01-05"] = [{"id": "a", "text": "t", "category": "공부", "done": True}]
        self.assertEqual(with_defaults(json.loads(json.dumps(d))), d)


if __name__ == "__main__":
    unittest.main()
