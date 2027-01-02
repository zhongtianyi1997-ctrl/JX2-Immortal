"""Read the operator's public directory on demand. No game or account data is sent."""
import http.client
import json
import sys

HOST = "jx2-immortal-api.novagpscambodia.workers.dev"
LIMIT = 8192


def read(path, expected):
    # A fixed HTTPS destination with default certificate checks and no redirects.
    connection = http.client.HTTPSConnection(HOST, timeout=6)
    try:
        connection.request("GET", path, headers={"Accept": "application/json"})
        response = connection.getresponse()
        if response.status != expected or response.headers.get_content_type() != "application/json":
            raise ValueError("Unexpected response")
        body = response.read(LIMIT + 1)
        if len(body) > LIMIT:
            raise ValueError("Response too large")
        data = json.loads(body)
        if not isinstance(data, dict):
            raise ValueError("Invalid response")
        return data
    finally:
        connection.close()


def check():
    data = read("/health", 200)
    flags = ("serverListed", "gameLoginVerified", "updateReady", "registrationEnabled", "jpEnabled")
    if (data.get("service") != "JX2 Immortal" or type(data.get("apiVersion")) is not int
            or data["apiVersion"] != 1 or data.get("apiOnline") is not True
            or any(type(data.get(k)) is not bool for k in flags)):
        raise ValueError("Unexpected service")
    listed = data["serverListed"]
    directory = read("/api/client/server-list", 200 if listed else 503)
    ini = directory.get("ini")
    if (directory.get("ok") is not listed or not isinstance(ini, str)
            or (listed and not ini.startswith("[List]\r\n")) or (not listed and ini)):
        raise ValueError("Directory and API disagree")
    return {key: data[key] for key in flags}


def summary():
    try:
        data = check()
    except (OSError, http.client.HTTPException, ValueError, RecursionError):
        return ("មិនអាចផ្ទៀងផ្ទាត់ Cloudflare API ឬបញ្ជី Server បានទេ។\n"
                f"សាកពិនិត្យ https://{HOST}/health\nការកំណត់ហ្គេមនៅដដែល។")
    def state(name):
        return "បើក" if data[name] else "បិទ"
    listed = "មានឈ្មោះក្នុងបញ្ជី" if data["serverListed"] else "មិនទាន់មានក្នុងបញ្ជី"
    login = "API រាយការណ៍ថាបានផ្ទៀងផ្ទាត់" if data["gameLoginVerified"] else "មិនទាន់បានផ្ទៀងផ្ទាត់"
    return (f"Cloudflare API   ·   អាចភ្ជាប់បាន\n{HOST}\n"
            f"Game Server   ·   {listed}\nLogin ក្នុងហ្គេម   ·   {login}\n"
            f"Update   {state('updateReady')}     Register   {state('registrationEnabled')}     JP   {state('jpEnabled')}\n"
            "ការពិនិត្យនេះមិនប្ដូរ Server ក្នុងហ្គេមទេ។")


if __name__ == "__main__":
    try:
        print(json.dumps(check()))
    except (OSError, http.client.HTTPException, ValueError, RecursionError) as exc:
        sys.exit(f"Could not verify {HOST} ({type(exc).__name__})")
