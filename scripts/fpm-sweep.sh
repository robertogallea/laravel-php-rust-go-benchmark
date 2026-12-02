#!/bin/bash
# One cell of the pm sizing sweep behind docs/variants.md. usage: fpm-sweep.sh "<docker cpu args>" <label> <static|dynamic> <max_children> <concurrency> <path>
# Needs bench/php-fpm-tuned built; uses container t04-sweep on host port 28002.
prof="$1"; pm="$3"; n="$4"; c="$5"; path="$6"
docker rm -f t04-sweep >/dev/null 2>&1
docker run -d --name t04-sweep $prof -p 28002:10000 --tmpfs /tmp/nginx:uid=82,gid=82,mode=755 -e APP_ENV=production -e APP_DEBUG=false -e APP_KEY=base64:AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA= -e SESSION_DRIVER=file -e CACHE_STORE=file -e LOG_CHANNEL=stderr -e DB_CONNECTION=sqlite -e DB_DATABASE=/app/database/database.sqlite -e PHP_FPM_PM=$pm -e PHP_FPM_MAX_CHILDREN=$n bench/php-fpm-tuned:ba601b0 >/dev/null
until curl -s -o /dev/null -f http://127.0.0.1:28002/up; do sleep 1; done
oha -z 5s -c $c --no-tui -H 'Host: localhost' --output-format quiet "http://127.0.0.1:28002$path" >/dev/null
oha -z 10s -c $c --no-tui -H 'Host: localhost' --output-format json "http://127.0.0.1:28002$path" | python3 -c "
import json,sys; d=json.load(sys.stdin); print('$2 $pm n=$n c=$c', 'rps=%.0f'%d['summary']['requestsPerSec'], 'p50=%.1fms'%(d['latencyPercentiles']['p50']*1000), 'p99=%.1fms'%(d['latencyPercentiles']['p99']*1000), 'ok=',d['statusCodeDistribution'])"
docker rm -f t04-sweep >/dev/null
