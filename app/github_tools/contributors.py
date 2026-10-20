import requests

MASSBANK_DATA_API = (
    "https://api.github.com/repos/MassBank/MassBank-data/contents"
)


def fetch_massbank_contributors(db=None):

    try:
        response = requests.get(MASSBANK_DATA_API, timeout=15)

        if response.status_code != 200:
            return []

        data = response.json()

        contributors = []

        for item in data:

            if item.get("type") == "dir":

                name = item.get("name", "").strip()

                if not name.startswith("."):
                    contributors.append(name)

        return sorted(contributors)

    except Exception:
        return []