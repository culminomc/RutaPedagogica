import django.db.models.deletion
from django.db import migrations, models


def aplicar_sql(apps, schema_editor):
    if schema_editor.connection.vendor != "microsoft":
        return
    sentencias = [
        "IF COL_LENGTH('home_rutatematicapage','video_archivo_id') IS NULL ALTER TABLE home_rutatematicapage ADD video_archivo_id bigint NULL",
        "IF COL_LENGTH('home_rutabloque','video_archivo_id') IS NULL ALTER TABLE home_rutabloque ADD video_archivo_id bigint NULL",
        "IF COL_LENGTH('home_descubrimaspage','video_archivo_id') IS NULL ALTER TABLE home_descubrimaspage ADD video_archivo_id bigint NULL",
        "IF COL_LENGTH('home_explorarbloque','video_archivo_id') IS NULL ALTER TABLE home_explorarbloque ADD video_archivo_id bigint NULL",
        """
        IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'home_rutatematicapage_video_archivo_fk')
        ALTER TABLE home_rutatematicapage ADD CONSTRAINT home_rutatematicapage_video_archivo_fk
            FOREIGN KEY (video_archivo_id) REFERENCES wagtaildocs_document(id)
        """,
        """
        IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'home_rutabloque_video_archivo_fk')
        ALTER TABLE home_rutabloque ADD CONSTRAINT home_rutabloque_video_archivo_fk
            FOREIGN KEY (video_archivo_id) REFERENCES wagtaildocs_document(id)
        """,
        """
        IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'home_descubrimaspage_video_archivo_fk')
        ALTER TABLE home_descubrimaspage ADD CONSTRAINT home_descubrimaspage_video_archivo_fk
            FOREIGN KEY (video_archivo_id) REFERENCES wagtaildocs_document(id)
        """,
        """
        IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = 'home_explorarbloque_video_archivo_fk')
        ALTER TABLE home_explorarbloque ADD CONSTRAINT home_explorarbloque_video_archivo_fk
            FOREIGN KEY (video_archivo_id) REFERENCES wagtaildocs_document(id)
        """,
    ]
    with schema_editor.connection.cursor() as cursor:
        for sql in sentencias:
            cursor.execute(sql)


def revertir_sql(apps, schema_editor):
    if schema_editor.connection.vendor != "microsoft":
        return
    with schema_editor.connection.cursor() as cursor:
        for nombre, tabla in (
            ("home_rutatematicapage_video_archivo_fk", "home_rutatematicapage"),
            ("home_rutabloque_video_archivo_fk", "home_rutabloque"),
            ("home_descubrimaspage_video_archivo_fk", "home_descubrimaspage"),
            ("home_explorarbloque_video_archivo_fk", "home_explorarbloque"),
        ):
            cursor.execute(
                f"IF EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = '{nombre}') ALTER TABLE {tabla} DROP CONSTRAINT {nombre}"
            )
        for tabla in (
            "home_rutatematicapage",
            "home_rutabloque",
            "home_descubrimaspage",
            "home_explorarbloque",
        ):
            cursor.execute(
                f"IF COL_LENGTH('{tabla}','video_archivo_id') IS NOT NULL ALTER TABLE {tabla} DROP COLUMN video_archivo_id"
            )


CAMPO_VIDEO = models.ForeignKey(
    blank=True,
    help_text="Elegí el video que ya está en Documentos. Después pulsá Publicar.",
    null=True,
    on_delete=django.db.models.deletion.SET_NULL,
    related_name="+",
    to="wagtaildocs.document",
    verbose_name="video de la página",
)

CAMPO_VIDEO_BLOQUE = models.ForeignKey(
    blank=True,
    help_text="Elegí el video que ya está en Documentos.",
    null=True,
    on_delete=django.db.models.deletion.SET_NULL,
    related_name="+",
    to="wagtaildocs.document",
    verbose_name="video",
)


class Migration(migrations.Migration):

    dependencies = [
        ("home", "0008_apariencia_portada"),
        ("wagtaildocs", "0014_alter_document_file_size"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            state_operations=[
                migrations.AddField(model_name="rutatematicapage", name="video_archivo", field=CAMPO_VIDEO),
                migrations.AddField(model_name="descubrimaspage", name="video_archivo", field=CAMPO_VIDEO),
                migrations.AddField(model_name="rutabloque", name="video_archivo", field=CAMPO_VIDEO_BLOQUE),
                migrations.AddField(model_name="explorarbloque", name="video_archivo", field=CAMPO_VIDEO_BLOQUE),
            ],
            database_operations=[
                migrations.RunPython(aplicar_sql, revertir_sql),
            ],
        ),
    ]
