# my_ddns
Open Source DDNS, with connectors

## Requirements

- Python 3^
- pip

## Installation

On Linux, download or clone this repository and run:

```bash
bash install.sh
```

The script downloads the latest published stable GitHub release into
`./my_ddns`, creates an isolated Python virtual environment, and installs
that release's dependencies. It requires curl and Python 3.10+ with venv
support. On Debian/Ubuntu, use `bash install.sh --install-deps` to explicitly
install the OS prerequisites first. To choose another destination, pass
`--dest /path/to/my_ddns`. An existing destination is never overwritten.

After creating your connector configuration (`config.txt`) in the installed
directory, run `./venv/bin/python main.py` from that directory. Installation
does not start the updater or modify DNS records.

For a manual installation, use pip and the requirements.txt file.

## Usage

For now, connector used is hardcoded. Modify to meet your needs.

(Old mail in a box connector command, to be modified in short future :)
`python3 main.py {ddns domain} {miab domain} {username} {password}`

For a normal usage, the parameters have to be specified as `--parameter-name=parameter-value`

Here a PowerDNS command exemple:
`python3 main.py --domain="test.exemple.org." --instance-url="https://pdns.exemple.org" --zone="exemple.org" --user="user" --api-key="some_api_key"`

The script checks for IP changes immediately, then waits 300 seconds (5 minutes) between checks by default.
To check every 15 minutes, add `--update-interval=900` to the command line or put
`update-interval=900` on its own line in `config.txt` when running without arguments.
Use a positive whole number of seconds.

## Compatibility

You will find [here](compatibility.md) the basic compatibility list, with a little part of roadmap