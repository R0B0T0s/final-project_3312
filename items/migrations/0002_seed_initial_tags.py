from django.db import migrations

INITIAL_TAGS = ["Electronics", "Bags", "Keys", "Clothing", "Wallet", "Other"]


def create_tags(apps, schema_editor):
    Tag = apps.get_model("items", "Tag")
    for name in INITIAL_TAGS:
        Tag.objects.get_or_create(name=name)


def remove_tags(apps, schema_editor):
    Tag = apps.get_model("items", "Tag")
    Tag.objects.filter(name__in=INITIAL_TAGS).delete()


class Migration(migrations.Migration):
    dependencies = [
        ("items", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_tags, remove_tags),
    ]
