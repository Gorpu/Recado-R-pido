pipeline {
    // O agente precisa de Git, Bash, Python 3.11+ com venv, binutils e tar.
    agent { label 'linux' }

    options {
        skipDefaultCheckout()
        timeout(time: 30, unit: 'MINUTES')
    }

    stages {
        stage('Checkout') {
            steps {
                // O pacote Python é importado pelo nome do diretório.
                dir('combraca') {
                    checkout scm
                }
            }
        }

        stage('Dependências') {
            steps {
                dir('combraca') {
                    sh '''
                        python3 -m venv --clear .venv-linux
                        .venv-linux/bin/python -m pip install -r requirements.txt 'pyinstaller>=6,<7'
                    '''
                }
            }
        }

        stage('Testes') {
            steps {
                dir('combraca') {
                    sh 'PYTHONPATH=.. .venv-linux/bin/python -m unittest discover -s tests'
                }
            }
        }

        stage('Build Linux') {
            steps {
                dir('combraca') {
                    sh 'bash build-linux.sh'
                    sh 'tar -czf output/recado-rapido-linux.tar.gz -C output/combraca-linux Combraca install-service-debian.sh'
                }
                archiveArtifacts artifacts: 'combraca/output/recado-rapido-linux.tar.gz', fingerprint: true
            }
        }
    }
}
