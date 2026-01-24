#!/bin/bash
# Simple TubeArchivist proxy using curl
# This script will be called from the Docker container

method="$1"
path="$2"
data_file="$3"

base_url="http://172.18.9.33:8000"
token="0f254b2e37a4df47b00e9bb851e47bce05c5b65f"

# Build curl command
curl_cmd="curl -s"
curl_cmd="$curl_cmd -H 'Host: macro-nas.local:8000'"
curl_cmd="$curl_cmd -H 'Authorization: Token $token'"
curl_cmd="$curl_cmd -H 'Accept: application/json'"
curl_cmd="$curl_cmd -H 'Content-Type: application/json'"
curl_cmd="$curl_cmd -X $method"

if [ -n "$data_file" ]; then
    curl_cmd="$curl_cmd --data @$data_file"
fi

curl_cmd="$curl_cmd $base_url$path"

# Execute curl command
eval $curl_cmd