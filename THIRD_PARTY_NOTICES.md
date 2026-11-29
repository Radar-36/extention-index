# Radar36 extension catalog third-party notices

Radar36-authored catalog material is available under the [MIT License](LICENSE).
Third-party programs, libraries, and container base images retain their own
copyright and license terms.

## Indexed extensions

| Catalog entry | Upstream component and terms |
|---|---|
| `amass` | OWASP Amass under Apache 2.0. The Radar36 build applies a local patch. [Bundled license](amass/app/LICENSE.Amass) · [Upstream license](https://github.com/owasp-amass/amass/blob/79299dce87b0085db0f2f4ef3e9c52cccb49f514/LICENSE) |
| `dirb` | Debian's DIRB package under GPL-2.0-or-later. [Debian copyright](https://metadata.ftp-master.debian.org/changelogs/main/d/dirb/dirb_2.22%2Bdfsg-5_copyright) |
| `httpx`, `katana`, `naabu`, `subfinder`, `uncover` | ProjectDiscovery tools under MIT. [HTTPx](https://github.com/projectdiscovery/httpx/blob/v1.12.0/LICENSE.md) · [Katana](https://github.com/projectdiscovery/katana/blob/v1.8.0/LICENSE.md) · [Naabu](https://github.com/projectdiscovery/naabu/blob/v2.6.1/LICENSE.md) · [Subfinder](https://github.com/projectdiscovery/subfinder/blob/v2.17.0/LICENSE.md) · [Uncover](https://github.com/projectdiscovery/uncover/blob/v1.2.1/LICENSE.md) |
| `nginx-web` | NGINX under BSD-2-Clause. [Upstream license](https://nginx.org/LICENSE) |
| `testssl`, `testssl-copy` | testssl.sh under GPLv2. [Upstream license](https://github.com/testssl/testssl.sh/blob/v3.2.4/LICENSE) |
| `vnc-desktop` | Includes x11vnc under GPL-2.0-or-later and noVNC core files under MPL-2.0. Other desktop packages and bundled assets have their own terms. [x11vnc copyright](https://sources.debian.org/src/x11vnc/0.9.16-9/debian/copyright) · [noVNC licenses](https://github.com/novnc/noVNC/blob/v1.3.0/LICENSE.txt) |

These references cover selected direct dependencies from the build recipes.
Check the contents of the exact image digest before distributing it, including
base layers and dependencies. Supply the notices and corresponding source
required by the applicable component licenses.

## External services

External providers govern commercial access and use of their data. For
`uncover` and configured discovery providers, review the applicable account and
data terms. [Shodan InternetDB](https://internetdb.shodan.io/) ·
[Censys Starter terms](https://censys.com/self-service-subscription-terms-of-service/) ·
[FOFA membership terms](https://en.fofa.info/ENMemberService.pdf)
