import sqlite3
import unittest

from sql_statements import ddl_commnad_list, query_select_program_with_provider

NOW = "2026-05-15T12:00:00Z"
PROGRAMS = {
    "past": "2026-05-15T11:59:59Z",
    "future": "2026-05-15T12:00:01Z",
    "exact now": "2026-05-15T12:00:00Z",
    "blank": "   ",
    "legacy past day": "2026-05-14",
    "legacy same day": "2026-05-15",
    "legacy future day": "2026-05-16",
}


class OpenProgramTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        for ddl in ddl_commnad_list:
            self.conn.execute(ddl)
        self.conn.execute("INSERT INTO tbl_language VALUES ('en', 'English')")
        self.conn.execute("INSERT INTO tbl_provider (pr_id, pr_name, pr_type) VALUES (1, 'Provider', 'University')")
        for pm_id, (name, deadline) in enumerate(PROGRAMS.items(), start=1):
            self.conn.execute(
                "INSERT INTO tbl_program (pm_id, pm_name, pm_description, level, pm_type, app_end_date) "
                "VALUES (?, ?, 'desc', 'phd', 'other', ?)",
                (pm_id, name, deadline),
            )
            self.conn.execute("INSERT INTO tbl_program_language VALUES (?, 'en')", (pm_id,))
            self.conn.execute("INSERT INTO tbl_provider_assignment VALUES (?, 1)", (pm_id,))

    def tearDown(self):
        self.conn.close()

    def test_only_open_programs_are_listed(self):
        rows = self.conn.execute(query_select_program_with_provider, {"now": NOW}).fetchall()
        names = {row[1] for row in rows}
        self.assertEqual(names, {"future", "blank", "legacy same day", "legacy future day"})


if __name__ == "__main__":
    unittest.main()