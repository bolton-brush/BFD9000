"""Exercise the physical record detail page and its navigation."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from typing import override

from BFD9000.conf import AuthUser
from django.test import TestCase, override_settings
from django.urls import get_script_prefix, reverse, set_script_prefix

from archive.models import (
    Coding,
    Collection,
    Device,
    Encounter,
    Identifier,
    PhysicalLocation,
    PhysicalRecord,
    Subject,
)


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"
        },
    },
    FORCE_SCRIPT_NAME=None,
)
class PhysicalRecordDetailTests(TestCase):
    """Check access, rendering, and links at the root and under a prefix."""

    @override
    def setUp(self) -> None:
        """Create a synthetic record with its required relationships."""
        collection = Collection.objects.create(short_name="TEST", full_name="Test")
        subject = Subject.objects.create(
            birth_date=date(2000, 1, 1), collection=collection
        )
        encounter = Encounter.objects.create(
            subject=subject,
            actual_period_start=date(2010, 1, 1),
            procedure_code=Coding.objects.create(system="urn:test", code="visit"),
        )
        record_type = Coding.objects.create(
            system="urn:test", code="cast", display="Plaster cast"
        )
        self.record: PhysicalRecord = PhysicalRecord.objects.create(
            encounter=encounter, record_type=record_type, operator=""
        )
        self.user: AuthUser = AuthUser.objects.create_user(username="reader")

    def test_detail_requires_login(self) -> None:
        """Redirect signed-out visitors to login."""
        reply = self.client.get(f"/physical-records/{self.record.pk}/")
        self.assertEqual(reply.status_code, 302)
        self.assertIn("next=", reply.headers["Location"])

    def test_missing_record_returns_not_found(self) -> None:
        """Return 404 for an ID that does not exist."""
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/physical-records/0/").status_code, 404)

    def test_optional_fields_have_empty_states(self) -> None:
        """Show a readable page when only required fields are filled."""
        self.client.force_login(self.user)
        reply = self.client.get(f"/physical-records/{self.record.pk}/")
        self.assertContains(reply, "Plaster cast")
        self.assertContains(reply, "No storage locations recorded.")
        self.assertContains(reply, "No identifiers recorded.")
        self.assertContains(reply, "Not recorded", count=4)

    def test_detail_renders_record_fields_and_prefixed_links(self) -> None:
        """Show recorded data and link to the correct subject and encounter."""
        self.record.sequence_number = 17
        self.record.acquisition_datetime = datetime(2010, 1, 1, 13, 30, tzinfo=UTC)
        self.record.notes = "Synthetic note"
        self.record.operator = "Fixture operator"
        self.record.device = Device.objects.create(display_name="Fixture device")
        self.record.save()
        for cabinet, shelf, slot in (
            ("C01", "Shelf A", "Slot 1"),
            ("C02", "Shelf B", "Slot 2"),
        ):
            self.record.locations.add(
                PhysicalLocation.objects.create(cabinet=cabinet, shelf=shelf, slot=slot)
            )
        self.record.identifiers.add(
            Identifier.objects.create(system="urn:test", value="Test identifier")
        )
        self.client.force_login(self.user)
        previous_prefix = get_script_prefix()
        self.addCleanup(set_script_prefix, previous_prefix)
        set_script_prefix("/bfd9000/")
        reply = self.client.get(
            f"/physical-records/{self.record.pk}/", SCRIPT_NAME="/bfd9000"
        )
        for text in (
            "Plaster cast",
            "17",
            "2010-01-01 13:30",
            "Synthetic note",
            "Fixture operator",
            "Fixture device",
            "C01",
            "Shelf A",
            "Slot 1",
            "C02",
            "Shelf B",
            "Slot 2",
            "Test identifier",
            "View encounter (API)",
        ):
            self.assertContains(reply, text)
        for path in (
            reverse("archive:subject_detail", args=[self.record.subject.pk]),
            reverse("archive:api:encounter-detail", args=[self.record.encounter.pk]),
            reverse("archive:physical_records"),
        ):
            self.assertTrue(path.startswith("/bfd9000/"))
            self.assertContains(reply, f'href="{path}"')

    def test_list_link_keeps_deployment_prefix(self) -> None:
        """Compare the rendered browser URL with Django's detail route."""
        self.client.force_login(self.user)
        self.addCleanup(set_script_prefix, get_script_prefix())
        for prefix in ("", "/bfd9000", "/mount/0"):
            with self.subTest(prefix=prefix):
                set_script_prefix(prefix or "/")
                reply = self.client.get("/physical-records/", SCRIPT_NAME=prefix)
                script = reply.content.decode()
                links = re.findall(
                    r'"([^"\n]*physical-records/0/)"\.replace\(\s*/((?:\\.|[^/])+)/,\s*`([^`]+)`\s*\)',
                    script,
                )
                self.assertEqual(
                    len(links), 1, "Expected one physical record detail link"
                )
                url, find, replacement = links[0]
                actual = re.sub(
                    find,
                    replacement.replace("${record.id}", str(self.record.pk)),
                    url,
                    count=1,
                )
                self.assertEqual(
                    actual,
                    reverse("archive:physical_record_detail", args=[self.record.pk]),
                )
