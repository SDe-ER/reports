# Copyright (c) 2026, SDCE and contributors
# For license information, please see license.txt

from sijill.correspondence.setup import make_roles


def execute():
	"""The Correspondence roles must exist before the new DocTypes are synced (their permissions name them)."""
	make_roles()
