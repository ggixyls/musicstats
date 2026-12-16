
pipeline {
    agent any

    options {
        timestamps()
        disableConcurrentBuilds()
    }

    environment {
        PATH = "/opt/homebrew/bin:/usr/local/bin:${env.HOME}/.docker/bin:${env.PATH}"
        IMAGE = 'ghcr.io/ggixyls/musicstats'
        DEPLOY_HOST = '192.168.64.3'
        COMPOSE_PROJECT_NAME = 'musicstats-ci'
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm

                script {
                    env.IMAGE_TAG = sh(
                        script: 'git rev-parse HEAD',
                        returnStdout: true
                    ).trim()
                }
            }
        }

        stage('Lint and Tests') {
            steps {
                withCredentials([
                    string(
                        credentialsId: 'ci-db-password',
                        variable: 'CI_DB_PASSWORD'
                    )
                ]) {
                    sh '''
                        docker compose -f compose.ci.yml \
                            up -d --wait db

                        docker compose -f compose.ci.yml \
                            run --rm tests
                    '''
                }
            }
        }

        stage('Build') {
            steps {
                sh '''
                    docker build \
                        --platform linux/arm64 \
                        -t "$IMAGE:$IMAGE_TAG" .
                '''
            }
        }

        stage('Push to Registry') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'ghcr-credentials',
                        usernameVariable: 'GHCR_USER',
                        passwordVariable: 'GHCR_TOKEN'
                    )
                ]) {
                    sh '''
                        set +x
                        printf '%s' "$GHCR_TOKEN" | \
                            docker login ghcr.io \
                            -u "$GHCR_USER" --password-stdin

                        docker push "$IMAGE:$IMAGE_TAG"
                        docker logout ghcr.io
                    '''
                }
            }
        }

        stage('Deploy') {
            steps {
                withCredentials([
                    sshUserPrivateKey(
                        credentialsId: 'ubuntu-ssh',
                        keyFileVariable: 'SSH_KEY',
                        usernameVariable: 'SSH_USER'
                    ),
                    usernamePassword(
                        credentialsId: 'ghcr-credentials',
                        usernameVariable: 'GHCR_USER',
                        passwordVariable: 'GHCR_TOKEN'
                    )
                ]) {
                    sh '''
                        set +x

                        scp -i "$SSH_KEY" \
                            compose.deploy.yml \
                            "$SSH_USER@$DEPLOY_HOST:~/musicstats/"
                        
                        scp -r -i "$SSH_KEY" \
                            monitoring \
                            "$SSH_USER@$DEPLOY_HOST:~/musicstats/"

                        printf '%s' "$GHCR_TOKEN" | \
                            ssh -i "$SSH_KEY" \
                            "$SSH_USER@$DEPLOY_HOST" \
                            "docker login ghcr.io -u '$GHCR_USER' --password-stdin"

                        ssh -i "$SSH_KEY" \
                            "$SSH_USER@$DEPLOY_HOST" \
                            "cd ~/musicstats &&
                            IMAGE_TAG=$IMAGE_TAG docker compose -f compose.deploy.yml pull &&
                            IMAGE_TAG=$IMAGE_TAG docker compose -f compose.deploy.yml up -d --no-build --wait &&
                            sed -i 's/^IMAGE_TAG=.*/IMAGE_TAG=$IMAGE_TAG/' .env &&
                            docker logout ghcr.io"
                    '''
                }
            }
        }

        stage('Smoke Test') {
            steps {
                sh '''
                    curl --fail --silent --show-error \
                        --retry 10 \
                        --retry-delay 3 \
                        --retry-connrefused \
                        "http://$DEPLOY_HOST:8000/health"
                '''
            }
        }
    }

    post {
        always {
            withCredentials([
                string(
                    credentialsId: 'ci-db-password',
                    variable: 'CI_DB_PASSWORD'
                )
            ]) {
                sh '''
                    docker compose -f compose.ci.yml \
                        down -v --remove-orphans
                '''
            }
        }

        success {
            echo 'MusicStats deployed successfully!'
        }

        failure {
            echo 'Pipeline failed!'
        }
    }
}
