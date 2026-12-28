"""
Smoke tests for Dataverse deployment validation.

These tests verify basic functionality:
1. API endpoints respond correctly
2. Search works (Solr integration)
3. Datasets are accessible
4. File downloads work
5. User authentication works

Run with:
    pytest tests/integration/test_smoke.py -v --dataverse-url=https://your-instance.com

With API token for authenticated tests:
    pytest tests/integration/test_smoke.py -v \
        --dataverse-url=https://your-instance.com \
        --api-token=your-api-token
"""

import hashlib
import pytest
import requests


def _err(response):
    """Format concise HTTP status + body snippet for assertion failures."""
    return f"HTTP {response.status_code}: {response.text[:300]}"


class TestAPIHealth:
    """Tests for API health and basic endpoints."""

    @pytest.mark.smoke
    @pytest.mark.api
    def test_api_version(self, api_session, dataverse_url):
        """Verify /api/info/version returns correct version."""
        response = api_session.get(f"{dataverse_url}/api/info/version")
        assert response.status_code == 200, _err(response)

        data = response.json()
        assert data.get("status") == "OK"
        assert "version" in data.get("data", {})

        version = data["data"]["version"]
        assert version.startswith("6."), f"Expected version 6.x, got {version}"

    @pytest.mark.smoke
    @pytest.mark.api
    def test_api_server_info(self, api_session, dataverse_url):
        """Verify /api/info/server returns server info."""
        response = api_session.get(f"{dataverse_url}/api/info/server")
        assert response.status_code == 200, _err(response)

        data = response.json()
        assert data.get("status") == "OK"

    @pytest.mark.smoke
    @pytest.mark.api
    def test_api_settings(self, api_session, dataverse_url):
        """Verify public settings endpoint works."""
        response = api_session.get(f"{dataverse_url}/api/info/settings/:Languages")
        # May return 404 if setting doesn't exist, or 200 if it does
        assert response.status_code in [200, 404], _err(response)


class TestSearch:
    """Tests for Solr search functionality."""

    @pytest.mark.smoke
    @pytest.mark.api
    def test_search_endpoint_responds(self, api_session, dataverse_url):
        """Verify search endpoint responds."""
        response = api_session.get(f"{dataverse_url}/api/search", params={"q": "*"})
        assert response.status_code == 200, _err(response)

        data = response.json()
        assert data.get("status") == "OK"
        assert "data" in data

    @pytest.mark.smoke
    @pytest.mark.api
    def test_search_returns_results_structure(self, api_session, dataverse_url):
        """Verify search returns proper result structure."""
        response = api_session.get(f"{dataverse_url}/api/search", params={"q": "*"})
        assert response.status_code == 200, _err(response)

        data = response.json()
        search_data = data.get("data", {})

        assert "items" in search_data
        assert "total_count" in search_data
        assert isinstance(search_data["total_count"], int)

    @pytest.mark.smoke
    @pytest.mark.api
    def test_search_with_filter(self, api_session, dataverse_url):
        """Verify search with type filter works."""
        response = api_session.get(
            f"{dataverse_url}/api/search",
            params={"q": "*", "type": "dataset"}
        )
        assert response.status_code == 200, _err(response)

        data = response.json()
        items = data.get("data", {}).get("items", [])
        # If there are results, they should all be datasets
        for item in items:
            assert item.get("type") == "dataset"


class TestDataverse:
    """Tests for dataverse (collection) functionality."""

    @pytest.mark.smoke
    @pytest.mark.api
    def test_root_dataverse_exists(self, api_session, dataverse_url):
        """Verify root dataverse is accessible (tries 'root' then first dataverse)."""
        # Try 'root' first (standard Dataverse setup)
        response = api_session.get(f"{dataverse_url}/api/dataverses/root")
        if response.status_code == 404:
            # Fall back to ID 1 (common for migrated instances)
            response = api_session.get(f"{dataverse_url}/api/dataverses/1")

        assert response.status_code == 200, f"No root dataverse found. Status: {response.status_code}"

        data = response.json()
        assert data.get("status") == "OK"
        assert "data" in data
        assert "name" in data["data"]

    @pytest.mark.smoke
    @pytest.mark.api
    def test_root_dataverse_contents(self, api_session, dataverse_url):
        """Verify root dataverse contents can be listed."""
        # Try 'root' first
        response = api_session.get(f"{dataverse_url}/api/dataverses/root/contents")
        if response.status_code == 404:
            # Fall back to ID 1
            response = api_session.get(f"{dataverse_url}/api/dataverses/1/contents")

        assert response.status_code == 200

        data = response.json()
        assert data.get("status") == "OK"


class TestDatasets:
    """Tests for dataset functionality."""

    @pytest.mark.smoke
    @pytest.mark.api
    def test_datasets_endpoint(self, api_session, dataverse_url):
        """Verify datasets can be retrieved via search."""
        response = api_session.get(
            f"{dataverse_url}/api/search",
            params={"q": "*", "type": "dataset", "per_page": 1}
        )
        assert response.status_code == 200, _err(response)

        data = response.json()
        items = data.get("data", {}).get("items", [])

        if len(items) > 0:
            # Try to get the first dataset directly
            dataset = items[0]
            global_id = dataset.get("global_id")
            if global_id:
                detail_response = api_session.get(
                    f"{dataverse_url}/api/datasets/:persistentId",
                    params={"persistentId": global_id}
                )
                # Should get 200 for published or 403 for unpublished
                assert detail_response.status_code in [200, 403]

    @pytest.mark.smoke
    @pytest.mark.api
    @pytest.mark.slow
    def test_dataset_by_id(self, api_session, dataverse_url):
        """Verify dataset retrieval by ID works."""
        # Try to get dataset with ID 1 (may not exist)
        response = api_session.get(f"{dataverse_url}/api/datasets/1")
        # 200 if exists, 404 if not
        assert response.status_code in [200, 404]


class TestSolrIndexing:
    """Tests to verify Solr indexing status."""

    @pytest.mark.smoke
    @pytest.mark.api
    def test_index_status_endpoint(self, api_session, dataverse_url, api_token):
        """Verify index status endpoint works on localhost (admin API is blocked on public URLs)."""
        if "localhost" not in dataverse_url and "127.0.0.1" not in dataverse_url:
            pytest.skip("Admin index status is intentionally blocked over public HTTPS")

        response = api_session.get(f"{dataverse_url}/api/admin/index/status")
        assert response.status_code == 200, _err(response)

        data = response.json()
        assert data.get("status") == "OK"

    @pytest.mark.smoke
    @pytest.mark.api
    def test_solr_direct_ping(self, api_session, dataverse_url):
        """Verify Solr responds (only works if Solr is accessible)."""
        # Note: Solr is usually only accessible from localhost
        # This test may fail if run remotely
        try:
            solr_url = dataverse_url.replace(":8080", ":8983").replace(":443", ":8983").replace(":80", ":8983")
            response = requests.get(f"{solr_url}/solr/collection1/admin/ping", timeout=5)
            if response.status_code == 200:
                data = response.json()
                assert data.get("status") == "OK"
        except requests.exceptions.ConnectionError:
            pytest.skip("Solr not directly accessible from test runner")


class TestWebInterface:
    """Tests for web interface accessibility."""

    @pytest.mark.smoke
    def test_homepage_loads(self, dataverse_url):
        """Verify homepage returns 200."""
        response = requests.get(dataverse_url, timeout=30)
        assert response.status_code == 200

    @pytest.mark.smoke
    def test_homepage_contains_dataverse(self, dataverse_url):
        """Verify homepage contains expected content."""
        response = requests.get(dataverse_url, timeout=30)
        assert response.status_code == 200
        # Check for common Dataverse page elements
        content = response.text.lower()
        assert "dataverse" in content or "dataset" in content

    @pytest.mark.smoke
    def test_https_redirect(self, dataverse_url):
        """Verify HTTP redirects to HTTPS (if applicable)."""
        if dataverse_url.startswith("https://"):
            http_url = dataverse_url.replace("https://", "http://")
            response = requests.get(http_url, allow_redirects=False, timeout=10)
            # Should redirect to HTTPS
            if response.status_code == 301 or response.status_code == 302:
                location = response.headers.get("Location", "")
                assert location.startswith("https://")


class TestAuthentication:
    """Tests for authentication endpoints."""

    @pytest.mark.smoke
    @pytest.mark.api
    def test_builtin_users_endpoint(self, api_session, dataverse_url):
        """Verify builtin-users endpoint exists (may be blocked)."""
        response = api_session.get(f"{dataverse_url}/api/builtin-users")
        # Endpoint may be blocked (403) or require POST (405) or work (200)
        assert response.status_code in [200, 403, 405]

    @pytest.mark.smoke
    @pytest.mark.api
    def test_api_token_validates(self, api_session, dataverse_url, api_token):
        """Verify API token works for authenticated endpoints."""
        if not api_token:
            pytest.skip("API token required for this test")

        response = api_session.get(f"{dataverse_url}/api/users/:me")
        assert response.status_code == 200

        data = response.json()
        assert data.get("status") == "OK"
        assert "data" in data


class TestUCLAConfiguration:
    """Tests for UCLA-specific branding, metadata blocks, and licenses."""

    @pytest.mark.smoke
    @pytest.mark.api
    def test_metadata_blocks_loaded(self, api_session, dataverse_url):
        """Verify core metadata blocks (and custom blocks when enabled) are loaded."""
        response = api_session.get(f"{dataverse_url}/api/metadatablocks")
        assert response.status_code == 200, _err(response)

        blocks = {b.get("name") for b in response.json().get("data", [])}
        assert "citation" in blocks, f"Core citation metadata block missing; found {blocks}"

    @pytest.mark.smoke
    @pytest.mark.api
    def test_licenses_configured(self, api_session, dataverse_url):
        """Verify active deposit licenses are configured."""
        response = api_session.get(f"{dataverse_url}/api/licenses")
        assert response.status_code == 200, _err(response)

        licenses = response.json().get("data", [])
        assert len(licenses) >= 1, "Expected at least one active license"

    @pytest.mark.smoke
    @pytest.mark.api
    def test_footer_copyright_configured(self, dataverse_url):
        """Verify UCLA branding/copyright renders on the homepage."""
        response = requests.get(dataverse_url, timeout=30)
        assert response.status_code == 200, _err(response)
        assert "uc regents" in response.text.lower(), "Expected UCLA 'UC Regents' footer copyright on homepage"


class TestSecurityHardening:
    """Tests that sensitive admin endpoints are blocked over public HTTP(S)."""

    @pytest.mark.smoke
    @pytest.mark.api
    def test_public_admin_api_blocked(self, dataverse_url):
        """Verify /api/admin/index is not exposed publicly (Apache redirect or 403)."""
        if "localhost" in dataverse_url or "127.0.0.1" in dataverse_url:
            pytest.skip("Admin API is intentionally reachable on localhost")

        response = requests.get(
            f"{dataverse_url}/api/admin/index",
            allow_redirects=False,
            timeout=10,
        )
        assert response.status_code in [301, 302, 303, 401, 403, 404], (
            f"Public /api/admin/index should be blocked, got HTTP {response.status_code}"
        )

    @pytest.mark.smoke
    @pytest.mark.api
    def test_matrix_param_admin_api_blocked(self, dataverse_url):
        """Verify matrix-parameter paths like /api;x/admin/index/status cannot bypass Apache/Anubis."""
        if "localhost" in dataverse_url or "127.0.0.1" in dataverse_url:
            pytest.skip("Admin API is intentionally reachable on localhost")

        response = requests.get(
            f"{dataverse_url}/api;x/admin/index/status",
            allow_redirects=False,
            timeout=10,
        )
        assert response.status_code in [301, 302, 303, 400, 401, 403, 404], (
            f"Matrix-param admin bypass should be blocked, got HTTP {response.status_code}"
        )


class TestS3Integration:
    """Tests for S3 storage integration."""

    @pytest.mark.smoke
    @pytest.mark.api
    def test_storage_driver_configured(self, api_session, dataverse_url, api_token):
        """Verify storage driver settings (requires auth)."""
        if not api_token:
            pytest.skip("API token required for admin endpoint")

        # Check for S3 configuration via API
        # This is informational - actual S3 functionality tested via file upload/download
        response = api_session.get(f"{dataverse_url}/api/info/settings/:FileAccessDefault")
        # Setting may or may not exist
        assert response.status_code in [200, 404]

    @pytest.mark.smoke
    @pytest.mark.api
    @pytest.mark.slow
    def test_file_download_retrievable(self, api_session, dataverse_url):
        """Verify at least one published unrestricted file actually downloads bytes (not 404)."""
        max_full_download_bytes = 10 * 1024 * 1024  # 10 MB cap to keep smoke tests fast
        response = api_session.get(
            f"{dataverse_url}/api/search",
            params={"q": "*", "type": "file", "per_page": 50},
        )

        if response.status_code != 200:
            pytest.skip("Could not search for files")

        items = response.json().get("data", {}).get("items", [])
        if not items:
            pytest.skip("No indexed files found in instance")

        # Prefer the smallest unrestricted file so full MD5 verification finishes quickly
        unrestricted = [item for item in items if not item.get("restricted", False) and item.get("file_id")]
        if not unrestricted:
            pytest.skip("No unrestricted published files found to test anonymous download")

        file_item = min(
            unrestricted,
            key=lambda item: item.get("size_in_bytes") if item.get("size_in_bytes") is not None else 10**12,
        )
        file_id = file_item["file_id"]
        file_size = file_item.get("size_in_bytes")
        full_download = file_size is not None and file_size <= max_full_download_bytes

        # Request format=original so tabular-ingested files (CSV/Stata/etc.) return
        # the original deposited bytes matching Dataverse's stored MD5 checksum.
        with requests.get(
            f"{dataverse_url}/api/access/datafile/{file_id}",
            params={"format": "original"},
            allow_redirects=True,
            stream=not full_download,
            timeout=30,
        ) as download_response:
            assert download_response.status_code == 200, (
                f"Unrestricted file {file_id} failed download with HTTP {download_response.status_code} "
                f"(possible storageidentifier or S3 bucket mismatch)"
            )
            if full_download:
                content = download_response.content
                assert len(content) > 0, f"Downloaded file {file_id} was empty (0 bytes)"

                expected_md5 = file_item.get("md5")
                if expected_md5:
                    actual_md5 = hashlib.md5(content).hexdigest()
                    assert actual_md5 == expected_md5, (
                        f"Checksum mismatch for file {file_id}: expected MD5 {expected_md5}, got {actual_md5}"
                    )
            else:
                first_chunk = next(download_response.iter_content(chunk_size=65536), b"")
                assert len(first_chunk) > 0, f"Streamed file {file_id} returned 0 bytes"
