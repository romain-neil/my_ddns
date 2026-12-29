import os.path
import time
import sys

from typing import List

from connector.CloudflareConnector import CloudflareConnector
from connector.MailInABoxConnector import MailInABoxConnector
from connector.PowerDnsConnector import PowerDnsConnector
from util.text import get_public_ip, get_public_ipv6, info


def parse_params(param_list: List[str]) -> dict:
    parsed_params_list = {}

    for p in param_list:
        if not p.__contains__('='):
            continue
        if p.startswith('--'):
            p = p.removeprefix('--')

        param: List[str] = p.split('=')
        parsed_params_list[str(param[0])] = str(param[1])

    return parsed_params_list


def main():
    current_ip = ""
    current_ipv6 = ""

    parameters = {}

    if len(sys.argv) > 1:
        parameters = parse_params(sys.argv)
    else:
        # Parameters are stored in a config file
        params = []
        with open('./config.txt') as file:
            for line in file:
                params.append(line.rstrip())

        parameters = parse_params(params)

    try:
        update_interval = int(parameters.pop('update-interval', '300'))
        if update_interval <= 0:
            raise ValueError
    except ValueError:
        sys.exit('update-interval must be a positive integer in seconds')

    # Set connector independant vars
    domain = str(parameters.get('domain'))
    file = str(parameters.get('file'))

    # Check if domain parameter is a filename
    if domain is None and file is not None:
        if os.path.exists('./' + file):
            domain = []

            with open('./' + file) as file:
                domain.append(line.rstrip() for line in file)

    # Check requested connector
    connector_type = parameters.get('type')
    match connector_type:
        case 'power_dns':
            connector = PowerDnsConnector()
        case 'miab':
            connector = MailInABoxConnector()
        case 'cloudflare':
            connector = CloudflareConnector()
        case _:
            raise Exception('Unknown connector type')

    required_parameters = connector.get_optionals_parameters()
    for parameter in required_parameters:
        if parameters.get(parameter) is None:
            raise f"Required parameter {parameter} is missing"

    # For each parameter, set it in the connector
    for param in parameters:
        connector.set_optional_parameter(param, parameters.get(param))

    should_update_ipv4 = True
    should_update_ipv6 = True

    only_update = parameters.get('only-update')
    if only_update is not None:
        #  --only-update=ipv4 or ipv6
        if only_update == 'ipv4':
            should_update_ipv6 = False
        else:
            should_update_ipv4 = False

    while True:
        ip_to_update_list = []
        last_ip = get_public_ip()
        last_ipv6 = get_public_ipv6()

        if last_ip != current_ip and should_update_ipv4:
            ip_to_update_list.append(last_ip)
            current_ip = last_ip
            info(f"Public ip is no longer anymore {current_ip}, now it's {last_ip}")

        if last_ipv6 != current_ipv6 and should_update_ipv6:
            ip_to_update_list.append(last_ipv6)
            current_ipv6 = last_ipv6
            info(f"Public ipv6 is no longer anymore {current_ipv6}, now it's {last_ipv6}")

        if ip_to_update_list:
            if isinstance(domain, list):
                for d in domain:
                    for ip in ip_to_update_list:
                        connector.update_dns(d, ip)
            else:
                for ip in ip_to_update_list:
                    connector.update_dns(domain, ip)

        time.sleep(update_interval)


if __name__ == "__main__":
    main()
