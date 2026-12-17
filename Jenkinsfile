pipeline {
    agent any

    options {
        timestamps()
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        timeout(time: 35, unit: 'MINUTES')
    }

    parameters {
        string(name: 'DEPLOY_HOST', defaultValue: '192.168.64.3', description: 'Ubuntu VM address (update if DHCP changes it)')
        string(name: 'IMAGE_PLATFORM', defaultValue: 'linux/arm64', description: 'Target machine Docker architecture')
    }

    environment {
        PATH = "/opt/homebrew/bin:/usr/local/bin:${env.HOME}/.docker/bin:${env.PATH}"
        IMAGE = 'ghcr.io/ggixyls/musicstats'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                script {
                    env.IMAGE_TAG = sh(script: 'git rev-parse HEAD', returnStdout: true).trim()
                }
                sh 'mkdir -p reports; rm -rf reports/mixed* reports/cache-*; docker version'
            }
        }

        stage('Lint and Tests') {
            steps {
                withCredentials([string(credentialsId: 'ci-db-password', variable: 'CI_DB_PASSWORD')]) {
                    sh '''
                        set -eu
                        export COMPOSE_PROJECT_NAME="musicstats-ci-$BUILD_NUMBER"
                        trap 'docker compose -f compose.ci.yml down -v --remove-orphans' EXIT
                        docker compose -f compose.ci.yml up -d --wait db redis
                        docker compose -f compose.ci.yml run --rm --no-deps tests
                    '''
                }
            }
        }

        stage('Build') {
            steps {
                sh '''
                    docker build --platform "$IMAGE_PLATFORM" \
                        --label "org.opencontainers.image.source=https://github.com/ggixyls/musicstats" \
                        --label "org.opencontainers.image.revision=$IMAGE_TAG" \
                        -t "$IMAGE:$IMAGE_TAG" .
                '''
            }
        }

        stage('Push to Registry') {
            steps {
                withCredentials([usernamePassword(credentialsId: 'ghcr-credentials', usernameVariable: 'GHCR_USER', passwordVariable: 'GHCR_TOKEN')]) {
                    sh '''
                        set +x
                        printf '%s' "$GHCR_TOKEN" | docker login ghcr.io -u "$GHCR_USER" --password-stdin
                        trap 'docker logout ghcr.io' EXIT
                        docker push "$IMAGE:$IMAGE_TAG"
                    '''
                }
            }
        }

        stage('Deploy') {
            steps {
                withCredentials([
                    sshUserPrivateKey(credentialsId: 'ubuntu-ssh', keyFileVariable: 'SSH_KEY', usernameVariable: 'SSH_USER'),
                    usernamePassword(credentialsId: 'ghcr-credentials', usernameVariable: 'GHCR_USER', passwordVariable: 'GHCR_TOKEN')
                ]) {
                    sh '''
                        set +x
                        # Require a host key previously verified by the operator.
                        ssh -o BatchMode=yes -i "$SSH_KEY" "$SSH_USER@$DEPLOY_HOST" 'mkdir -p ~/musicstats && test -f ~/musicstats/.env && docker ps >/dev/null'
                        scp -o BatchMode=yes -i "$SSH_KEY" -r compose.deploy.yml monitoring scripts "$SSH_USER@$DEPLOY_HOST:~/musicstats/"
                        printf '%s' "$GHCR_TOKEN" | ssh -o BatchMode=yes -i "$SSH_KEY" "$SSH_USER@$DEPLOY_HOST" "docker login ghcr.io -u '$GHCR_USER' --password-stdin"
                        trap 'ssh -o BatchMode=yes -i "$SSH_KEY" "$SSH_USER@$DEPLOY_HOST" "docker logout ghcr.io" || true' EXIT
                        ssh -o BatchMode=yes -i "$SSH_KEY" "$SSH_USER@$DEPLOY_HOST" "cd ~/musicstats && bash scripts/deploy.sh '$IMAGE_TAG'"
                    '''
                }
            }
        }

        stage('Smoke Test') {
            steps {
                sh '''
                    curl --fail --silent --show-error --retry 10 --retry-delay 3 --retry-connrefused \
                      "http://$DEPLOY_HOST:8000/health" > reports/smoke.json
                    python3 -c 'import json; d=json.load(open("reports/smoke.json")); assert d["status"]=="ok" and d["database"]=="connected"; print(d)'
                    curl -fsS "http://$DEPLOY_HOST:9090/-/healthy"
                    curl -fsS "http://$DEPLOY_HOST:3000/api/health"
                '''
            }
        }

        stage('Prepare Load Data and Verify Backup') {
            steps {
                withCredentials([sshUserPrivateKey(credentialsId: 'ubuntu-ssh', keyFileVariable: 'SSH_KEY', usernameVariable: 'SSH_USER')]) {
                    sh '''
                        ssh -o BatchMode=yes -i "$SSH_KEY" "$SSH_USER@$DEPLOY_HOST" \
                          'cd ~/musicstats && docker compose -f compose.deploy.yml exec -T api python -m app.seed_load' > reports/seed.json
                        cat reports/seed.json
                        ssh -o BatchMode=yes -i "$SSH_KEY" "$SSH_USER@$DEPLOY_HOST" \
                          'cd ~/musicstats && docker compose -f compose.deploy.yml exec -T backup sh /opt/musicstats/backup-now.sh && docker compose -f compose.deploy.yml exec -T backup sh /opt/musicstats/restore-check.sh' > reports/restore.txt
                        cat reports/restore.txt
                    '''
                }
            }
        }

        stage('Load Test (JMeter)') {
            steps {
                sh '''
                    uid=$(python3 -c 'import json; print(json.load(open("reports/seed.json"))["user_id"])')
                    tid=$(python3 -c 'import json; print(json.load(open("reports/seed.json"))["track_id"])')
                    bash scripts/run-load.sh "$DEPLOY_HOST" "$uid" "$tid"
                '''
            }
        }
    }

    post {
        always {
            archiveArtifacts artifacts: 'reports/**/*', allowEmptyArchive: true
        }
        success {
            echo 'MusicStats deployed, backup restored and SLA verified.'
        }
        failure {
            echo 'Pipeline failed; inspect stage logs and any archived reports.'
        }
    }
}
