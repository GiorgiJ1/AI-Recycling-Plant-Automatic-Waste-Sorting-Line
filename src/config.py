# All settings for the model and the training in one place.

# data
NUM_CLASSES = 6
IMG_SIZE = 128
BATCH_SIZE = 32

# model
CHANNELS = (32, 64, 128, 256)  
HIDDEN_UNITS = 128              
CLASSIFIER_DROPOUT = 0.4        

# training
EPOCHS = 60
LEARNING_RATE = 1e-3
WEIGHT_DECAY = 1e-2            
LABEL_SMOOTHING = 0.1          