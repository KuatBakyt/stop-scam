from django.db import migrations

CREATE_FUNCTION = """
CREATE OR REPLACE FUNCTION audit_log_reject_change() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only';
END;
$$ LANGUAGE plpgsql;
"""

CREATE_TRIGGER = """
CREATE TRIGGER audit_log_no_update_delete
BEFORE UPDATE OR DELETE ON audit_log
FOR EACH ROW EXECUTE FUNCTION audit_log_reject_change();
"""

DROP_TRIGGER = "DROP TRIGGER IF EXISTS audit_log_no_update_delete ON audit_log;"
DROP_FUNCTION = "DROP FUNCTION IF EXISTS audit_log_reject_change();"


class Migration(migrations.Migration):
    dependencies = [
        ("audit", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(
            sql=CREATE_FUNCTION + CREATE_TRIGGER,
            reverse_sql=DROP_TRIGGER + DROP_FUNCTION,
        ),
    ]
