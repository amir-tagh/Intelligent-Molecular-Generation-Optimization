"""Recovery-enabled ChEMBL REST API client."""

import time

from urllib.parse import quote, urljoin, urlsplit

import requests

from v8.chembl.chembl_cache import ChEMBLCache


class ChEMBLClient:

    BASE_URL = "https://www.ebi.ac.uk/chembl/api/data/"

    def __init__(
        self,
        database,
        request_interval=0.5,
        max_retries=5,
        page_size=1000,
    ):

        self.cache = ChEMBLCache(database)

        self.request_interval = request_interval
        self.max_retries = max_retries
        self.page_size = page_size

        self.session = requests.Session()

        self.session.headers.update({
            "Accept": "application/json",
            "User-Agent": "IMGO-ChEMBL-Screening/8.0"
        })

        self.last_request = 0.0
        self.cache_hits = 0
        self.remote_requests = 0

        status = self.request("status.json")

        self.release = status["chembl_db_version"]

        print(
            f"Connected to {self.release}",
            flush=True
        )

    def request(self, endpoint, params=None):

        url = urljoin(self.BASE_URL, endpoint)

        parsed = urlsplit(url)

        if (
            parsed.scheme != "https"
            or parsed.netloc != "www.ebi.ac.uk"
            or not parsed.path.startswith(
                "/chembl/api/data/"
            )
        ):
            raise ValueError(f"Invalid API URL: {url}")

        for attempt in range(self.max_retries + 1):

            elapsed = time.monotonic() - self.last_request

            if elapsed < self.request_interval:

                time.sleep(
                    self.request_interval - elapsed
                )

            self.last_request = time.monotonic()
            self.remote_requests += 1

            try:

                response = self.session.get(
                    url,
                    params=params,
                    timeout=(10, 120)
                )

            except (
                requests.ConnectionError,
                requests.Timeout
            ):

                if attempt == self.max_retries:
                    raise

                time.sleep(min(60, 2 ** attempt))
                continue

            if response.status_code in (
                429, 500, 502, 503, 504
            ):

                if attempt == self.max_retries:
                    response.raise_for_status()

                delay = min(60, 2 ** attempt)

                retry_after = response.headers.get(
                    "Retry-After", ""
                )

                if retry_after.isdigit():
                    delay = max(delay, int(retry_after))

                print(
                    f"HTTP {response.status_code}: "
                    f"retrying in {delay}s",
                    flush=True
                )

                time.sleep(delay)
                continue

            response.raise_for_status()

            data = response.json()

            if not isinstance(data, dict):
                raise ValueError("Invalid API response")

            return data

        raise RuntimeError("API retry limit exceeded")

    @staticmethod
    def validate(data, collection=None):

        if not isinstance(data, dict):
            raise ValueError("Invalid response object")

        if collection is not None:

            if not isinstance(data.get(collection), list):
                raise ValueError(
                    f"Missing collection: {collection}"
                )

            if not isinstance(data.get("page_meta"), dict):
                raise ValueError(
                    "Missing pagination metadata"
                )

            if "next" not in data["page_meta"]:
                raise ValueError(
                    "Missing pagination continuation"
                )

        return data

    def get(self, endpoint, params=None, collection=None):

        params = params or {}

        cached = self.cache.get(
            self.release,
            endpoint,
            params
        )

        if cached is not None:

            self.validate(cached, collection)
            self.cache_hits += 1

            return cached

        data = self.request(endpoint, params)

        self.validate(data, collection)

        self.cache.put(
            self.release,
            endpoint,
            params,
            data
        )

        return data

    def paginate(self, endpoint, collection, params=None):

        params = dict(params or {})
        params.setdefault("limit", self.page_size)

        visited = set()

        while endpoint:

            page_key = self.cache.key(
                self.release,
                endpoint,
                params
            )

            if page_key in visited:
                raise RuntimeError("Pagination loop detected")

            visited.add(page_key)

            data = self.get(
                endpoint,
                params,
                collection=collection
            )

            yield from data[collection]

            endpoint = data["page_meta"]["next"]

            params = {}

    def molecule(self, chembl_id):

        return self.get(
            f"molecule/{quote(chembl_id, safe='')}.json"
        )

    def exact_search(self, smiles):

        return list(self.paginate(
            "molecule.json",
            "molecules",
            {
                "molecule_structures__canonical_smiles": smiles
            }
        ))

    def inchikey_search(self, inchikey):

        return list(self.paginate(
            "molecule.json",
            "molecules",
            {
                "molecule_structures__standard_inchi_key":
                    inchikey
            }
        ))

    def similarity_search(self, smiles, threshold=80):

        if not 0 <= threshold <= 100:
            raise ValueError(
                "Similarity threshold must be 0-100"
            )

        encoded = quote(smiles, safe="")

        return list(self.paginate(
            f"similarity/{encoded}/{threshold}.json",
            "molecules"
        ))

    def activities(self, chembl_id):

        return list(self.paginate(
            "activity.json",
            "activities",
            {
                "molecule_chembl_id": chembl_id,
                "standard_type__in": "IC50,EC50,Ki,Kd"
            }
        ))

    def target(self, chembl_id):

        return self.get(
            f"target/{quote(chembl_id, safe='')}.json"
        )

    def assay(self, chembl_id):

        return self.get(
            f"assay/{quote(chembl_id, safe='')}.json"
        )

    def document(self, chembl_id):

        return self.get(
            f"document/{quote(chembl_id, safe='')}.json"
        )

    def statistics(self):

        return {
            "release": self.release,
            "remote_requests": self.remote_requests,
            "cache_hits": self.cache_hits,
            "cached_responses": self.cache.count(
                self.release
            )
        }
