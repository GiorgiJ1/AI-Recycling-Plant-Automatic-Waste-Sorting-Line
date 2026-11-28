# All settings for the model and the training in one place.

# data
NUM_CLASSES = 6
IMG_SIZE = 128
BATCH_SIZE = 32

# model
CHANNELS = (32, 64, 128, 256)   # stem, stage 1, stage 2, stage 3
HIDDEN_UNITS = 128              # size of the hidden layer in the classifier
CLASSIFIER_DROPOUT = 0.4        # dropout before the first linear layer

# training
EPOCHS = 60
LEARNING_RATE = 1e-3
WEIGHT_DECAY = 1e-2             # regularization (L2 style, used by AdamW)
LABEL_SMOOTHING = 0.1           # makes the model less over-confident