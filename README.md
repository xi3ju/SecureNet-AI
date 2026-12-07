<div align="center">

<img src="assets/banner.png" width="100%" alt="SecureNet AI â Network Intrusion Detection System"/>

![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=for-the-badge&logo=python&logoColor=white)
![TensorFlow](https://img.shields.io/badge/TensorFlow-2.18-FF6F00?style=for-the-badge&logo=tensorflow&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.1-000000?style=for-the-badge&logo=flask&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.7-F7931E?style=for-the-badge&logo=scikit-learn&logoColor=white)

**A Flask web app that detects network attacks in real time using a CNN-LSTM deep learning model trained on the CIC-IDS2017 dataset.**

</div>

---

## ð Results

| Metric | Score |
|:---|:---:|
| **Test accuracy** | **97.41%** (113,229 test flows) |
| Weighted F1-score | 0.97 |
| Best validation accuracy | 97.41% |
| Final training accuracy | 97.17% |

Strong on the attacks that matter most â **BENIGN F1 0.98, DDoS F1 0.99, PortScan F1 0.91, DoS Hulk F1 0.99**. Rare classes with almost no samples in the data (Bot: 62 flows, Infiltration: 2, SQL Injection: 1) score near 0 â an honest data limitation, not a model bug. Macro-average F1 is 0.59 for the same reason.

## ð§  Model

![Architecture](assets/architecture.png)

**CNN-LSTM, 15 attack classes** â Conv1D(64) â Dropout â Conv1D(128) â Dropout â LSTM(100) â Dense softmax. CNN layers learn local patterns in network flows; the LSTM learns the sequence. Trained with early stopping, learning-rate reduction and checkpointing (20 epochs max, GPU).

**Classes detected:** BENIGN, DDoS, PortScan, DoS Hulk, DoS GoldenEye, DoS slowloris, DoS Slowhttptest, FTP-Patator, SSH-Patator, Bot, Web Attack (Brute Force / XSS / SQL Injection), Infiltration, Heartbleed.

## â¨ Features

- ð User signup and login (SQLite)
- ð Dashboard for traffic analysis and attack detection
- ð Paste or upload network flow features â instant attack classification
- ð Full training notebook with accuracy curves and confusion matrix

## ð ï¸ Tech Stack

Python 3.11 Â· Flask 3.1 Â· TensorFlow/Keras 2.18 Â· scikit-learn Â· imbalanced-learn (SMOTE) Â· pandas Â· NumPy Â· SQLite Â· HTML/CSS/JS

## ð Setup

1. Clone the repo:
   ```
   git clone https://github.com/xi3ju/SecureNet-AI.git
   cd SecureNet-AI
   ```
2. Install dependencies:
   ```
   pip install -r requirements.txt
   ```
3. Download the CIC-IDS2017 CSV files (search "CIC-IDS2017 UNB") and place them in a `dataset/` folder.
4. Run:
   ```
   python app.py
   ```
5. Open http://localhost:5000

## ð Run the training notebook

`jupyter notebook network-intrusion-detection-cic-ids-dataset.ipynb`

Run all cells to reproduce data prep, SMOTE, training and evaluation (accuracy curves and confusion matrix). You need the CIC-IDS2017 CSVs in `dataset/` first â see Setup step 3.

## ð Project Structure

- `app.py` â Flask application
- `models/` â trained model, scaler and label encoder
- `templates/` â HTML pages
- `network-intrusion-detection-cic-ids-dataset.ipynb` â model training notebook (data prep, SMOTE, training, evaluation)

## ð¦ Dataset

[CIC-IDS2017](https://www.unb.ca/cic/datasets/ids-2017.html) by the Canadian Institute for Cybersecurity. The raw CSVs are too large for GitHub, so download them separately (see Setup step 3).

---

## Limitations

- Rare attack classes score near 0 because they have almost no samples in the data (Bot: 62 flows, Infiltration: 2, SQL Injection: 1) — a data limitation, not a model bug. Macro-average F1 is 0.59 for the same reason.
- The CIC-IDS2017 CSVs are not in this repo — download them separately (see Setup step 3).
- `python app.py` runs the Flask development server; it is not a production deployment.


---

## ð©âð» Author

**Viju B** â B.E. CSE, Sathyabama Institute of Science and Technology Â· [GitHub](https://github.com/xi3ju) Â· [LinkedIn](https://www.linkedin.com/in/viju-b-4499823b4)

## Model files

The `models/` folder holds the trained model, the scaler and the label encoder:

- `cnn_lstm_intrusion_model.keras` - the trained CNN-LSTM model.
- `best_cnn_lstm_model.h5` - the best checkpoint of the trained model.
- `scaler.pkl` - the scaler used to normalize features before prediction.
- `label_encoder.pkl` - the label encoder that maps predictions back to attack names.






## How to use the web app

1. Start the app with `python app.py` and open http://localhost:5000.
2. Sign up for an account, then log in. Accounts are stored in SQLite.
3. From the dashboard, paste network flow features or upload them to get an instant attack classification.
4. The result names the predicted class, such as BENIGN, DDoS, or PortScan.


## How a prediction is made

1. **Features in:** the app takes network flow features, pasted in or uploaded from the dashboard.
2. **Scaled:** the scaler (`models/scaler.pkl`) normalizes the features before they are passed to the model.
3. **Model:** the CNN-LSTM model (`models/best_cnn_lstm_model.h5`) classifies the flow. The CNN layers learn local patterns in network flows and the LSTM layer learns the sequence.
4. **Label out:** the label encoder (`models/label_encoder.pkl`) maps the model's numeric prediction back to an attack name, such as BENIGN, DDoS, or PortScan.


## Reading the results

- **Headline numbers:** test accuracy is 97.41% on 113,229 test flows, and the weighted F1-score is 0.97. Weighted F1 weights each class by how many flows it has, so the common classes dominate it.
- **Strong classes:** the model scores well where it has data — BENIGN F1 0.98, DDoS F1 0.99, PortScan F1 0.91, and DoS Hulk F1 0.99.
- **Macro-average F1 is 0.59:** the macro average treats all 15 classes equally, so the rare classes pull it down even though the common classes score high.
- **Rare classes score near 0:** Bot has only 62 flows, Infiltration 2, and SQL Injection 1 in the data, so there is almost nothing to learn from or test on. This is a data limitation, not a model bug.


## Data preparation

- **Dataset:** the training data is the CIC-IDS2017 dataset. Download the CSV files (search "CIC-IDS2017 UNB") and place them in a `dataset/` folder — the CSVs are too large to be stored in this repository.
- **Class imbalance:** the notebook uses SMOTE to balance the classes before training, because some attack classes have very few flows.
- **Scaling:** features are normalized with the scaler saved as `models/scaler.pkl`, so training and prediction use the same scaling.
- **Reproducing it:** run all cells of `network-intrusion-detection-cic-ids-dataset.ipynb` to reproduce data preparation, SMOTE, training, and evaluation.


## Troubleshooting

- **Dataset not found:** the CIC-IDS2017 CSVs are not stored in this repository. Download them and place them in a `dataset/` folder before running the notebook.
- **Model files missing:** the app needs the trained model, scaler, and label encoder in `models/` to make predictions. If a file is missing, re-run the training notebook, which reproduces training and evaluation.
- **App will not start:** make sure the dependencies are installed with `pip install -r requirements.txt` and that nothing else is already using port 5000.
- **Notebook will not run:** start it with `jupyter notebook network-intrusion-detection-cic-ids-dataset.ipynb` after installing the dependencies.
