# sql_statements.py

# --- SQL Statements ---

# sql command to create table for institutions
command_create_table_provider = '''
CREATE TABLE IF NOT EXISTS "tbl_provider" (
    "pr_id" INTEGER,
    "pr_name" TEXT NOT NULL,
    "pr_description" TEXT,
    "pr_type" TEXT NOT NULL,
    "city" TEXT,
    "country" TEXT,
    "pr_url" TEXT,
    "pr_note" TEXT,
    "pr_timestamp" TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY("pr_id" AUTOINCREMENT)
);
'''

# sql command to create table for programs
command_create_table_program = '''
CREATE TABLE IF NOT EXISTS "tbl_program" (
    "pm_id" INTEGER,
    "pm_name" TEXT NOT NULL,
    "pm_description" TEXT NOT NULL,
    "level" TEXT NOT NULL,
    "pm_type" TEXT NOT NULL,
    "theme" TEXT,
    "duration" INTEGER,
    "duration_type"	TEXT CHECK("duration_type" IN ('hours', 'days', 'weeks', 'months', 'years', '')),
    "eligible_gender" TEXT,
    "app_start_date" TEXT,
    "app_end_date" TEXT NOT NULL,
    "start_date" TEXT,
    "end_date" TEXT,
    "pm_url" TEXT,
    "delivery" TEXT,
    "instruction_medium" TEXT,
    "pm_note" TEXT,
    "pm_timestamp" TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY("pm_id")
);
'''

# sql command to create table for program-provider assignment
command_create_table_provider_assignment = '''
CREATE TABLE IF NOT EXISTS "tbl_provider_assignment" (
	"program_id"	INTEGER NOT NULL,
	"provider_id"	INTEGER NOT NULL,
	PRIMARY KEY("program_id","provider_id"),
	FOREIGN KEY("program_id") REFERENCES "tbl_program"("pm_id") ON DELETE CASCADE,
	FOREIGN KEY("provider_id") REFERENCES "tbl_provider"("pr_id") ON DELETE CASCADE
);
'''

# Language tables used by the search and details queries.
command_create_table_language = '''
CREATE TABLE IF NOT EXISTS "tbl_language" (
    "lan_iso" TEXT PRIMARY KEY,
    "language" TEXT NOT NULL UNIQUE
);
'''

command_create_table_program_language = '''
CREATE TABLE IF NOT EXISTS "tbl_program_language" (
    "pm_id" INTEGER NOT NULL,
    "lan_iso" TEXT NOT NULL,
    PRIMARY KEY ("pm_id", "lan_iso"),
    FOREIGN KEY ("pm_id") REFERENCES "tbl_program"("pm_id") ON DELETE CASCADE,
    FOREIGN KEY ("lan_iso") REFERENCES "tbl_language"("lan_iso") ON DELETE CASCADE
);
'''

# make a list of definition commands; safe to run on an empty or existing database
# because every statement uses CREATE TABLE IF NOT EXISTS.
ddl_commnad_list = [
    command_create_table_program,
    command_create_table_provider,
    command_create_table_language,
    command_create_table_provider_assignment,
    command_create_table_program_language,
]

# sql command to select data in table programs
query_select_program = 'SELECT * FROM tbl_program;'

# sql command to select data in table providers
query_select_provider = 'SELECT * FROM tbl_provider;'

# sql command to select combined data in tables programs and providers
query_select_program_with_provider = '''
SELECT
    p.pm_id AS program_id,
    p.pm_name AS "program",
    p.pm_description AS "about program",
    p.level AS "level",
    p.pm_type AS "type",
    p.theme AS "theme",
    p.duration AS program_duration_value,
    p.duration_type AS program_duration_type,
    p.eligible_gender AS "eligible gender",
    p.app_start_date AS "application starts on",
    p.app_end_date AS "application closes on",
    p.start_date AS "program starts on",
    p.end_date AS "program ends on",
    p.pm_url AS "link to program",
    p.delivery AS "delivery mode",
    (
        SELECT GROUP_CONCAT(language_name, '; ')
        FROM (
            SELECT DISTINCT l.language AS language_name
            FROM tbl_program_language pl
            JOIN tbl_language l ON pl.lan_iso = l.lan_iso
            WHERE pl.pm_id = p.pm_id
            ORDER BY language_name
        )
    ) AS "taught in",
    p.pm_note AS "please note",
    p.pm_timestamp AS program_timestamp,
    (
        SELECT GROUP_CONCAT(provider_name, '; ')
        FROM (
            SELECT DISTINCT pr.pr_name AS provider_name
            FROM tbl_provider_assignment pa
            JOIN tbl_provider pr ON pa.provider_id = pr.pr_id
            WHERE pa.program_id = p.pm_id
            ORDER BY provider_name
        )
    ) AS "provider"
FROM tbl_program p
WHERE EXISTS (
    SELECT 1
    FROM tbl_program_language pl
    JOIN tbl_language l ON pl.lan_iso = l.lan_iso
    WHERE pl.pm_id = p.pm_id
)

AND EXISTS (
    SELECT 1
    FROM tbl_provider_assignment pa
    JOIN tbl_provider pr ON pa.provider_id = pr.pr_id
    WHERE pa.program_id = p.pm_id
)
-- Open = deadline still in the future (strict: now < deadline).
-- :now is a UTC string 'YYYY-MM-DDTHH:MM:SSZ' from utc_now_text().
-- Legacy date-only values ('YYYY-MM-DD') count as open until the end of that UTC day.
-- Blank deadlines stay visible.
AND (
    TRIM(COALESCE(p.app_end_date, '')) = ''
    OR (
        CASE WHEN length(p.app_end_date) = 10
             THEN p.app_end_date || 'T23:59:59Z'
             ELSE p.app_end_date
        END
    ) > :now
);
'''


# sql command to select summary data in tables programs and providers
query_select_open_program = '''
SELECT
    p.pm_name AS "program",
    p.pm_description AS "about program",
    p.app_end_date AS "application closes on",
    p.pm_url AS "link to program",
    pr.pr_name AS "provider",
    pr.pr_url AS "link to provider"
FROM tbl_program p
JOIN tbl_provider_assignment pa ON p.pm_id = pa.program_id
JOIN tbl_provider pr ON pa.provider_id = pr.pr_id
WHERE p.app_end_date >= ?;
'''

# sql command to create table for feedback
command_create_table_feedback = '''
CREATE TABLE IF NOT EXISTS "tbl_feedback" (
	"fb_id"	INTEGER NOT NULL UNIQUE,
	"fb_user"	TEXT,
	"fb_email"	TEXT,
	"fb_message"	TEXT NOT NULL,
	"fb_timestamp"	TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
	PRIMARY KEY("fb_id" AUTOINCREMENT)
);
'''

# sql command to get data for find page



# sql commands to get data for program details
query_select_chosen_program = '''
SELECT
    p.pm_id AS program_id,
    p.pm_name AS "program",
    p.pm_description AS "about program",
    p.level AS "level",
    p.pm_type AS "type",
    p.theme AS "theme",
    p.duration AS program_duration_value,
    p.duration_type AS program_duration_type,
    p.eligible_gender AS "eligible gender",
    p.app_start_date AS "application starts on",
    p.app_end_date AS "application closes on",
    p.start_date AS "program starts on",
    p.end_date AS "program ends on",
    p.pm_url AS "link to program",
    p.delivery AS "delivery mode",
    GROUP_CONCAT(l.language, '; ') AS "taught in",  -- Concatenate language names
    p.pm_note AS "please note",
    p.pm_timestamp AS program_timestamp
FROM tbl_program p
JOIN tbl_program_language pl ON p.pm_id = pl.pm_id
JOIN tbl_language l ON pl.lan_iso = l.lan_iso
WHERE p.pm_id = :p_id  -- Use a parameter for the selected program ID
GROUP BY p.pm_id, p.pm_name, p.pm_description, p.level, p.pm_type, p.theme,
         p.duration, p.duration_type, p.eligible_gender, p.app_start_date,
         p.app_end_date, p.start_date, p.end_date, p.pm_url, p.delivery,
         p.pm_note, p.pm_timestamp;
'''

query_select_chosen_provider = '''
SELECT
    pr.pr_id AS provider_id,
    pr.pr_name AS "provider",
    pr.pr_description AS "about provider",
    pr.pr_type AS "type of institution",
    pr.city AS "city",
    pr.country AS "country",
    pr.pr_url AS "link to provider",
    pr.pr_note AS "note on provider",
    pr.pr_timestamp AS provider_timestamp
FROM tbl_provider pr
JOIN tbl_provider_assignment pa ON pr.pr_id = pa.provider_id
WHERE pa.program_id = :p_id;  -- Use the same program ID
'''




# sql command to get data for x
# sql command to get data for y
