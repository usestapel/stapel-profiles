# Metadata-only: `Profile.avatar` becomes a CdnRefField (a CharField subclass,
# same column, same max_length=500). The field now registers the avatar's CDN
# claim on every write path. `sqlmigrate` prints no DDL.

from django.db import migrations
from stapel_core.django.cdn import CdnRefField


class Migration(migrations.Migration):

    dependencies = [
        ('profiles', '0020_alter_display_name_max_length_80'),
    ]

    operations = [
        migrations.AlterField(
            model_name='profile',
            name='avatar',
            field=CdnRefField(
                blank=True,
                help_text="Avatar reference matching avatar_source: CDN 'avatar/<hash>' ref, a Gravatar email-hash, a plain URL, or an uploaded file key.",
                max_length=500,
                null=True,
            ),
        ),
    ]
