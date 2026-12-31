#!/bin/bash
# somente leitura. uso: watch_pod.sh <container> <prefixo-pod> ; imprime LAST=<timestamp> e EVENTS=<n>
export PATH=$PATH:~/google-cloud-sdk/bin
P=cerc2-receivables-stg-01; NS=directplus-stg
q="resource.type=\"k8s_container\" AND resource.labels.namespace_name=\"$NS\" AND resource.labels.container_name=\"$1\""
echo "LAST=$(timeout 50 gcloud logging read "$q" --project=$P --freshness=7d --limit=1 --format='value(timestamp)' 2>/dev/null | head -1)"
e="resource.type=\"k8s_pod\" AND resource.labels.namespace_name=\"$NS\" AND jsonPayload.involvedObject.name=~\"^$2-[a-z0-9]+-[a-z0-9]+\$\" AND jsonPayload.reason=~\"BackOff|Unhealthy|OOMKilling|Evicted|FailedMount\""
echo "EVENTS=$(timeout 50 gcloud logging read "$e" --project=$P --freshness=30m --limit=50 --format='value(jsonPayload.reason)' 2>/dev/null | wc -l)"
