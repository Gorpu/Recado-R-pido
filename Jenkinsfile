pipeline {
    // O agente precisa de Git, Bash, Python 3.11+ com venv e binutils.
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
                    sh 'echo "Versão do Python: $(python3 --version)"'
                    sh 'echo "Endereço IP: $(hostname -I)"'
                    sh 'bash build-linux.sh'
                    sh 'cp -p output/combraca-linux/Combraca output/combraca-linux/RecadoRapido'
                }
                archiveArtifacts artifacts: 'combraca/output/combraca-linux/RecadoRapido', fingerprint: true
            }
        }
    }
}
