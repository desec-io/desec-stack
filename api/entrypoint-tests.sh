#!/bin/bash -e

# wait for dependencies
echo "waiting for dependencies ..."
./wait-dbapi
./wait-ns

# start cron
/root/cronhook/start-cron.sh &

# seed for random test data; set the variable to repeat a run
export DESECSTACK_API_TEST_SEED=${DESECSTACK_API_TEST_SEED:-$RANDOM$RANDOM}

echo "Starting API tests with DESECSTACK_API_TEST_SEED=$DESECSTACK_API_TEST_SEED ..."
coverage run manage.py test -v 3 --noinput --parallel auto
coverage combine
coverage report
