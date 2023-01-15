pipeline {
  agent any

  environment {
    QT_QPA_PLATFORM="offscreen"
  }

  stages {
    stage('Test') {
      steps {
        echo "Testing..."
        sh 'sudo -E pip3 install pyqt5'
        sh 'sudo -E pip3 install cryptography'
        sh 'sudo -E pip3 install pycryptodome'
        sh 'sudo -E pip3 install pytest'
        sh 'sudo -E pip3 install pytest-mock'
        sh 'sudo -E pip3 install pytest_qt'
        sh 'sudo -E pip3 install buffer'
        sh 'sudo -E pip3 install pipreqs'
        sh 'sudo -E pip3 install pytest-xvfb'
        sh 'sudo -E pip3 install flaky'
        sh 'sudo -E python3 -m pytest ./tests/controller'
        sh 'sudo -E python3 -m pytest ./tests/services'
        sh 'sudo -E python3 -m pytest ./tests/tools'
        sh 'sudo -E python3 -m pytest ./tests/view'
        sh 'sudo -E python3 -m pytest ./tests/test_*.py'
      }
    }
  }
}

