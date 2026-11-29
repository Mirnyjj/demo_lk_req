import argparse
import re
from ipaddress import IPv4Address
from pathlib import Path


def domain_name(value: str) -> str:
    value = value.lower().rstrip(".")
    label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
    if len(value) > 249 or not re.fullmatch(rf"(?:{label}\.)+[a-z][a-z0-9-]*[a-z0-9]", value):
        raise argparse.ArgumentTypeError("Expected a DNS name without a scheme, port or path")
    return value


def certificate(name: str) -> str:
    return f"""    ssl_certificate /etc/letsencrypt/live/{name}/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/{name}/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;"""


def https_portal(host: str, locations: str, *, default: bool = False) -> str:
    listeners = "listen 127.0.0.1:8080;\n    listen 443 ssl default_server;" if default else "listen 443 ssl;"
    return f"""server {{
    {listeners}
    server_name {host};
{certificate(host)}

    location = /robots.txt {{
        default_type text/plain;
        return 200 "User-agent: *\\nAllow: /\\n";
    }}{locations}"""


def http_redirect(names: str, target: str, *, default: bool = False) -> str:
    listener = "80 default_server" if default else "80"
    return f"""
server {{
    listen {listener};
    server_name {names};
    access_log /var/log/nginx/access.log safe;
    error_log /dev/null;
    add_header X-Robots-Tag "noindex, nofollow" always;

    location ^~ /.well-known/acme-challenge/ {{
        root /var/www/acme;
        try_files $uri =404;
    }}

    location / {{
        return 308 https://{target}$request_uri;
    }}
}}
"""


def https_www_redirect(domain: str) -> str:
    return f"""
server {{
    listen 443 ssl;
    server_name www.{domain};
{certificate(domain)}
    access_log /var/log/nginx/access.log safe;
    error_log /dev/null;
    add_header X-Robots-Tag "noindex, nofollow" always;
    return 308 https://{domain}$request_uri;
}}
"""


def render(config: str, address: IPv4Address, domain: str | None = None) -> str:
    listener = "server {\n    listen 80;\n    server_name _;"
    if config.count(listener) != 1:
        raise ValueError("Expected a single portal listener in nginx.conf")
    prefix, locations = config.split(listener)
    # Locations with their own add_header directives override server headers.
    locations, count = re.subn(
        r"(?m)^( +)(add_header X-Content-Type-Options nosniff always;)$",
        r'\1\2\n\1add_header X-Robots-Tag "noindex, nofollow" always;',
        locations,
    )
    if not count:
        raise ValueError("Expected security headers in nginx.conf")
    ip = str(address)
    rendered = prefix + https_portal(ip, locations, default=True) + http_redirect(ip, ip, default=True)
    if domain:
        rendered += "\n" + https_portal(domain, locations)
        rendered += http_redirect(f"{domain} www.{domain}", domain) + https_www_redirect(domain)
    return rendered


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ip", type=IPv4Address)
    parser.add_argument("--domain", type=domain_name)
    args = parser.parse_args()
    source = Path(__file__).with_name("nginx.conf").read_text(encoding="utf-8")
    print(render(source, args.ip, args.domain), end="")
