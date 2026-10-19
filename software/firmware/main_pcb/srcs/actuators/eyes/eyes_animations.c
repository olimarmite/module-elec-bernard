#include "eyes_animations.h"
#include "utils.h"

// keyframe_t = { duration_ms, intensity (bits 7-4 = left eye, 3-0 = right eye, 0-15 each), &frame }

// mood_happy: 6 keyframes, 4 frames, 9280 ms
static const eyes_frame_t eyesFramesmood_happy[4] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011100,
      0b00100010,
      0b00100010,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011100,
      0b00100010,
      0b00100010,
      0b00000000,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111000,
      0b01000100,
      0b01000100,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111000,
      0b01000100,
      0b01000100,
      0b00000000,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111000,
      0b01000100,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111000,
      0b01000100,
      0b00000000,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationmood_happy[] PROGMEM = {
  { 3000, 0xFF, &eyesFramesmood_happy[0] },
  { 3000, 0xFF, &eyesFramesmood_happy[1] },
  { 80, 0x99, &eyesFramesmood_happy[2] },
  { 100, 0xFF, &eyesFramesmood_happy[3] },
  { 100, 0x99, &eyesFramesmood_happy[2] },
  { 3000, 0xFF, &eyesFramesmood_happy[1] }
};

// react_smile: 11 keyframes, 4 frames, 1720 ms
static const eyes_frame_t eyesFramesreact_smile[4] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationreact_smile[] PROGMEM = {
  { 100, 0x55, &eyesFramesreact_smile[0] },
  { 60, 0xFF, &eyesFramesreact_smile[1] },
  { 90, 0xFF, &eyesFramesreact_smile[2] },
  { 80, 0xCC, &eyesFramesreact_smile[1] },
  { 140, 0xFF, &eyesFramesreact_smile[3] },
  { 110, 0x88, &eyesFramesreact_smile[3] },
  { 110, 0xFF, &eyesFramesreact_smile[3] },
  { 110, 0xBB, &eyesFramesreact_smile[3] },
  { 110, 0xFF, &eyesFramesreact_smile[3] },
  { 110, 0xDD, &eyesFramesreact_smile[3] },
  { 700, 0xFF, &eyesFramesreact_smile[3] }
};

// react_look_right: 7 keyframes, 3 frames, 910 ms
static const eyes_frame_t eyesFramesreact_look_right[3] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00001100,
      0b00001100,
      0b00001100,
      0b00001100,
      0b00001100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00001100,
      0b00001100,
      0b00001100,
      0b00001100,
      0b00001100,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00000110,
      0b00000110,
      0b00000110,
      0b00000110,
      0b00000110,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000110,
      0b00000110,
      0b00000110,
      0b00000110,
      0b00000110,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000111,
      0b00000111,
      0b00000111,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000111,
      0b00000111,
      0b00000111,
      0b00000000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationreact_look_right[] PROGMEM = {
  { 50, 0xFF, &eyesFramesreact_look_right[0] },
  { 300, 0xFF, &eyesFramesreact_look_right[1] },
  { 100, 0xBB, &eyesFramesreact_look_right[1] },
  { 200, 0xFF, &eyesFramesreact_look_right[1] },
  { 100, 0xCC, &eyesFramesreact_look_right[2] },
  { 100, 0xFF, &eyesFramesreact_look_right[1] },
  { 60, 0xFF, &eyesFramesreact_look_right[0] }
};

// react_look_left: 7 keyframes, 3 frames, 1060 ms
static const eyes_frame_t eyesFramesreact_look_left[3] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00110000,
      0b00110000,
      0b00110000,
      0b00110000,
      0b00110000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00110000,
      0b00110000,
      0b00110000,
      0b00110000,
      0b00110000,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b01100000,
      0b01100000,
      0b01100000,
      0b01100000,
      0b01100000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b01100000,
      0b01100000,
      0b01100000,
      0b01100000,
      0b01100000,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b11100000,
      0b11100000,
      0b11100000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b11100000,
      0b11100000,
      0b11100000,
      0b00000000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationreact_look_left[] PROGMEM = {
  { 200, 0xFF, &eyesFramesreact_look_left[0] },
  { 300, 0xFF, &eyesFramesreact_look_left[1] },
  { 100, 0xBB, &eyesFramesreact_look_left[1] },
  { 200, 0xFF, &eyesFramesreact_look_left[1] },
  { 100, 0xCC, &eyesFramesreact_look_left[2] },
  { 100, 0xFF, &eyesFramesreact_look_left[1] },
  { 60, 0xFF, &eyesFramesreact_look_left[0] }
};

// react_look_front: 6 keyframes, 3 frames, 1410 ms
static const eyes_frame_t eyesFramesreact_look_front[3] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111100,
      0b00111100,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111100,
      0b00111100,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00011000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationreact_look_front[] PROGMEM = {
  { 70, 0x99, &eyesFramesreact_look_front[0] },
  { 120, 0xCC, &eyesFramesreact_look_front[1] },
  { 600, 0xFF, &eyesFramesreact_look_front[2] },
  { 250, 0xFF, &eyesFramesreact_look_front[1] },
  { 70, 0xAA, &eyesFramesreact_look_front[0] },
  { 300, 0xFF, &eyesFramesreact_look_front[1] }
};

// react_heart: 7 keyframes, 1 frames, 1010 ms
static const eyes_frame_t eyesFramesreact_heart[1] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00110110,
      0b01111111,
      0b01111111,
      0b00111110,
      0b00011100,
      0b00001000,
      0b00000000
    },
    { // right
      0b00000000,
      0b01101100,
      0b11111110,
      0b11111110,
      0b01111100,
      0b00111000,
      0b00010000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationreact_heart[] PROGMEM = {
  { 40, 0x88, &eyesFramesreact_heart[0] },
  { 90, 0xFF, &eyesFramesreact_heart[0] },
  { 100, 0x66, &eyesFramesreact_heart[0] },
  { 40, 0x99, &eyesFramesreact_heart[0] },
  { 90, 0xDD, &eyesFramesreact_heart[0] },
  { 130, 0x44, &eyesFramesreact_heart[0] },
  { 520, 0x22, &eyesFramesreact_heart[0] }
};

// mood_sad: 8 keyframes, 5 frames, 24450 ms
static const eyes_frame_t eyesFramesmood_sad[5] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000100,
      0b00000100,
      0b00111000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00100000,
      0b00100000,
      0b00011100,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000100,
      0b00111000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00100000,
      0b00011100,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011100,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00001000,
      0b00001000,
      0b01110000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b01000000,
      0b01000000,
      0b00111000,
      0b00000000
    }
  },
  { // 4
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000010,
      0b00000010,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00010000,
      0b00010000,
      0b00001110,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationmood_sad[] PROGMEM = {
  { 5000, 0xFF, &eyesFramesmood_sad[0] },
  { 125, 0xBB, &eyesFramesmood_sad[1] },
  { 200, 0x88, &eyesFramesmood_sad[2] },
  { 125, 0xBB, &eyesFramesmood_sad[1] },
  { 5000, 0xFF, &eyesFramesmood_sad[0] },
  { 5000, 0xFF, &eyesFramesmood_sad[3] },
  { 5000, 0xFF, &eyesFramesmood_sad[4] },
  { 4000, 0xBB, &eyesFramesmood_sad[1] }
};

// mood_bored: 4 keyframes, 3 frames, 10000 ms
static const eyes_frame_t eyesFramesmood_bored[3] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111111,
      0b00000000,
      0b00111111,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111111,
      0b00000000,
      0b00111111,
      0b00000000,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b11111100,
      0b00000000,
      0b11111100,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b11111100,
      0b00000000,
      0b11111100,
      0b00000000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationmood_bored[] PROGMEM = {
  { 4000, 0xBB, &eyesFramesmood_bored[0] },
  { 1000, 0xBB, &eyesFramesmood_bored[1] },
  { 4000, 0xBB, &eyesFramesmood_bored[0] },
  { 1000, 0xBB, &eyesFramesmood_bored[2] }
};

// react_annoyed: 2 keyframes, 2 frames, 1200 ms
static const eyes_frame_t eyesFramesreact_annoyed[2] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000110,
      0b00000110,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000110,
      0b00000110,
      0b00000000,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000110,
      0b00000110,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000110,
      0b00000110,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationreact_annoyed[] PROGMEM = {
  { 200, 0xFF, &eyesFramesreact_annoyed[0] },
  { 1000, 0xFF, &eyesFramesreact_annoyed[1] }
};

// mood_idle: 2 keyframes, 2 frames, 4200 ms
static const eyes_frame_t eyesFramesmood_idle[2] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00111100,
      0b01000010,
      0b01000010,
      0b01000010,
      0b00111100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00111100,
      0b01000010,
      0b01000010,
      0b01000010,
      0b00111100,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00111100,
      0b01000010,
      0b01000010,
      0b01000010,
      0b01000010,
      0b00111100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00111100,
      0b01000010,
      0b01000010,
      0b01000010,
      0b01000010,
      0b00111100,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationmood_idle[] PROGMEM = {
  { 200, 0xFF, &eyesFramesmood_idle[0] },
  { 4000, 0xFF, &eyesFramesmood_idle[1] }
};

// mood_cry: 22 keyframes, 21 frames, 2500 ms
static const eyes_frame_t eyesFramesmood_cry[21] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00100000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00100000,
      0b00100000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00100000,
      0b00100000,
      0b00100000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00100000,
      0b00100000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000100,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 4
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00100000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000100,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 5
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000100,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 6
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000100,
      0b00000100,
      0b00000000,
      0b00000000
    }
  },
  { // 7
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000100,
      0b00000100,
      0b00000100,
      0b00000000
    }
  },
  { // 8
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000100,
      0b00000100
    }
  },
  { // 9
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000100
    }
  },
  { // 10
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 11
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000100,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 12
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000100,
      0b00000100,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 13
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000100,
      0b00000100,
      0b00000100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 14
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000100,
      0b00000100
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00100000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 15
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000100
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00100000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 16
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00100000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 17
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00100000,
      0b00100000,
      0b00000000,
      0b00000000
    }
  },
  { // 18
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00100000,
      0b00100000,
      0b00100000,
      0b00000000
    }
  },
  { // 19
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00100000,
      0b00100000
    }
  },
  { // 20
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00100000
    }
  }
};

static const keyframe_t eyesAnimationmood_cry[] PROGMEM = {
  { 220, 0xFF, &eyesFramesmood_cry[0] },
  { 170, 0xFF, &eyesFramesmood_cry[1] },
  { 110, 0xFF, &eyesFramesmood_cry[2] },
  { 55, 0xFF, &eyesFramesmood_cry[3] },
  { 30, 0xFF, &eyesFramesmood_cry[4] },
  { 135, 0xFF, &eyesFramesmood_cry[5] },
  { 170, 0xFF, &eyesFramesmood_cry[6] },
  { 110, 0xFF, &eyesFramesmood_cry[7] },
  { 55, 0xFF, &eyesFramesmood_cry[8] },
  { 30, 0xFF, &eyesFramesmood_cry[9] },
  { 65, 0xFF, &eyesFramesmood_cry[10] },
  { 220, 0xFF, &eyesFramesmood_cry[11] },
  { 170, 0xFF, &eyesFramesmood_cry[12] },
  { 110, 0xFF, &eyesFramesmood_cry[13] },
  { 55, 0xFF, &eyesFramesmood_cry[14] },
  { 30, 0xFF, &eyesFramesmood_cry[15] },
  { 135, 0xFF, &eyesFramesmood_cry[16] },
  { 170, 0xFF, &eyesFramesmood_cry[17] },
  { 110, 0xFF, &eyesFramesmood_cry[18] },
  { 55, 0xFF, &eyesFramesmood_cry[19] },
  { 30, 0xFF, &eyesFramesmood_cry[20] },
  { 265, 0xFF, &eyesFramesmood_cry[10] }
};

// react_smile_sparkle: 20 keyframes, 10 frames, 2080 ms
static const eyes_frame_t eyesFramesreact_smile_sparkle[10] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000010,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000010,
      0b00000111,
      0b00000010,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    }
  },
  { // 4
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b01000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    }
  },
  { // 5
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    },
    { // right
      0b01000000,
      0b11100000,
      0b01000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    }
  },
  { // 6
    { // left
      0b00000000,
      0b01000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    }
  },
  { // 7
    { // left
      0b01000000,
      0b11100000,
      0b01000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    }
  },
  { // 8
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000010,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    }
  },
  { // 9
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000010,
      0b00000111,
      0b00000010,
      0b00011000,
      0b00100100,
      0b01000010,
      0b00000000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationreact_smile_sparkle[] PROGMEM = {
  { 80, 0x88, &eyesFramesreact_smile_sparkle[0] },
  { 160, 0xFF, &eyesFramesreact_smile_sparkle[1] },
  { 80, 0xEE, &eyesFramesreact_smile_sparkle[2] },
  { 80, 0xDD, &eyesFramesreact_smile_sparkle[3] },
  { 80, 0xBB, &eyesFramesreact_smile_sparkle[2] },
  { 160, 0xAA, &eyesFramesreact_smile_sparkle[1] },
  { 80, 0xAA, &eyesFramesreact_smile_sparkle[4] },
  { 80, 0xBB, &eyesFramesreact_smile_sparkle[5] },
  { 80, 0xDD, &eyesFramesreact_smile_sparkle[4] },
  { 80, 0xEE, &eyesFramesreact_smile_sparkle[1] },
  { 240, 0xFF, &eyesFramesreact_smile_sparkle[1] },
  { 80, 0xEE, &eyesFramesreact_smile_sparkle[1] },
  { 80, 0xDD, &eyesFramesreact_smile_sparkle[6] },
  { 80, 0xBB, &eyesFramesreact_smile_sparkle[7] },
  { 80, 0xAA, &eyesFramesreact_smile_sparkle[6] },
  { 160, 0xAA, &eyesFramesreact_smile_sparkle[1] },
  { 80, 0xBB, &eyesFramesreact_smile_sparkle[8] },
  { 80, 0xCC, &eyesFramesreact_smile_sparkle[9] },
  { 80, 0xEE, &eyesFramesreact_smile_sparkle[8] },
  { 160, 0xFF, &eyesFramesreact_smile_sparkle[1] }
};

// react_cold: 10 keyframes, 4 frames, 2000 ms
static const eyes_frame_t eyesFramesreact_cold[4] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00011100,
      0b00100010,
      0b00101010,
      0b00101010,
      0b00100010,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00011100,
      0b00100010,
      0b00101010,
      0b00101010,
      0b00100010,
      0b00011100,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00111000,
      0b01000100,
      0b01010100,
      0b01010100,
      0b01000100,
      0b00111000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00111000,
      0b01000100,
      0b01010100,
      0b01010100,
      0b01000100,
      0b00111000,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00001110,
      0b00010001,
      0b00010101,
      0b00010101,
      0b00010001,
      0b00001110,
      0b00000000
    },
    { // right
      0b00000000,
      0b00001110,
      0b00010001,
      0b00010101,
      0b00010101,
      0b00010001,
      0b00001110,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00100000,
      0b00010000,
      0b00001000,
      0b00000100,
      0b00001000,
      0b00010000,
      0b00100000
    },
    { // right
      0b00000000,
      0b00000100,
      0b00001000,
      0b00010000,
      0b00100000,
      0b00010000,
      0b00001000,
      0b00000100
    }
  }
};

static const keyframe_t eyesAnimationreact_cold[] PROGMEM = {
  { 200, 0xFF, &eyesFramesreact_cold[0] },
  { 200, 0xFF, &eyesFramesreact_cold[1] },
  { 200, 0xFF, &eyesFramesreact_cold[0] },
  { 200, 0xFF, &eyesFramesreact_cold[0] },
  { 200, 0xFF, &eyesFramesreact_cold[0] },
  { 200, 0xFF, &eyesFramesreact_cold[0] },
  { 200, 0xFF, &eyesFramesreact_cold[2] },
  { 200, 0xFF, &eyesFramesreact_cold[0] },
  { 200, 0xFF, &eyesFramesreact_cold[3] },
  { 200, 0xFF, &eyesFramesreact_cold[3] }
};

// react_heat: 12 keyframes, 12 frames, 1920 ms
static const eyes_frame_t eyesFramesreact_heat[12] PROGMEM = {
  { // 0
    { // left
      0b00100010,
      0b00010100,
      0b00101000,
      0b01000100,
      0b00100010,
      0b01111110,
      0b01010010,
      0b00111100
    },
    { // right
      0b00100010,
      0b00010000,
      0b00101000,
      0b01000100,
      0b00100010,
      0b01111110,
      0b01010010,
      0b00111100
    }
  },
  { // 1
    { // left
      0b00010100,
      0b00101000,
      0b01000100,
      0b00100010,
      0b00000000,
      0b01111110,
      0b01010010,
      0b00111100
    },
    { // right
      0b00010000,
      0b00101000,
      0b01000100,
      0b00100010,
      0b00000100,
      0b01111110,
      0b01010010,
      0b00111100
    }
  },
  { // 2
    { // left
      0b00101000,
      0b01000100,
      0b00100010,
      0b00000000,
      0b00101000,
      0b01111110,
      0b01001010,
      0b00111100
    },
    { // right
      0b00101000,
      0b01000100,
      0b00100010,
      0b00000100,
      0b00101000,
      0b01111110,
      0b01001010,
      0b00111100
    }
  },
  { // 3
    { // left
      0b01000100,
      0b00100010,
      0b00000000,
      0b00101000,
      0b01000100,
      0b01111110,
      0b01001010,
      0b00111100
    },
    { // right
      0b01000100,
      0b00100010,
      0b00000100,
      0b00101000,
      0b01000000,
      0b01111110,
      0b01001010,
      0b00111100
    }
  },
  { // 4
    { // left
      0b00100010,
      0b00000000,
      0b00101000,
      0b01000100,
      0b00100010,
      0b01111110,
      0b01001010,
      0b00111100
    },
    { // right
      0b00100010,
      0b00000100,
      0b00101000,
      0b01000000,
      0b00100010,
      0b01111110,
      0b01001010,
      0b00111100
    }
  },
  { // 5
    { // left
      0b00000000,
      0b00101000,
      0b01000100,
      0b00100010,
      0b00010100,
      0b01111110,
      0b01001010,
      0b00111100
    },
    { // right
      0b00000100,
      0b00101000,
      0b01000000,
      0b00100010,
      0b00010100,
      0b01111110,
      0b01001010,
      0b00111100
    }
  },
  { // 6
    { // left
      0b00101000,
      0b01000100,
      0b00100010,
      0b00010100,
      0b00101000,
      0b01111110,
      0b01001010,
      0b00111100
    },
    { // right
      0b00101000,
      0b01000000,
      0b00100010,
      0b00010100,
      0b00101000,
      0b01111110,
      0b01001010,
      0b00111100
    }
  },
  { // 7
    { // left
      0b01000100,
      0b00100010,
      0b00010100,
      0b00101000,
      0b00000000,
      0b01111110,
      0b01001010,
      0b00111100
    },
    { // right
      0b01000000,
      0b00100010,
      0b00010100,
      0b00101000,
      0b00000100,
      0b01111110,
      0b01001010,
      0b00111100
    }
  },
  { // 8
    { // left
      0b00100010,
      0b00010100,
      0b00101000,
      0b00000000,
      0b00100010,
      0b01111110,
      0b01010010,
      0b00111100
    },
    { // right
      0b00100010,
      0b00010100,
      0b00101000,
      0b00000100,
      0b00100010,
      0b01111110,
      0b01010010,
      0b00111100
    }
  },
  { // 9
    { // left
      0b00010100,
      0b00101000,
      0b00000000,
      0b00100010,
      0b00010100,
      0b01111110,
      0b01010010,
      0b00111100
    },
    { // right
      0b00010100,
      0b00101000,
      0b00000100,
      0b00100010,
      0b00010000,
      0b01111110,
      0b01010010,
      0b00111100
    }
  },
  { // 10
    { // left
      0b00101000,
      0b00000000,
      0b00100010,
      0b00010100,
      0b00101000,
      0b01111110,
      0b01010010,
      0b00111100
    },
    { // right
      0b00101000,
      0b00000100,
      0b00100010,
      0b00010000,
      0b00101000,
      0b01111110,
      0b01010010,
      0b00111100
    }
  },
  { // 11
    { // left
      0b00000000,
      0b00100010,
      0b00010100,
      0b00101000,
      0b01000100,
      0b01111110,
      0b01010010,
      0b00111100
    },
    { // right
      0b00000100,
      0b00100010,
      0b00010000,
      0b00101000,
      0b01000100,
      0b01111110,
      0b01010010,
      0b00111100
    }
  }
};

static const keyframe_t eyesAnimationreact_heat[] PROGMEM = {
  { 160, 0xFF, &eyesFramesreact_heat[0] },
  { 160, 0xFF, &eyesFramesreact_heat[1] },
  { 160, 0xFF, &eyesFramesreact_heat[2] },
  { 160, 0xFF, &eyesFramesreact_heat[3] },
  { 160, 0xFF, &eyesFramesreact_heat[4] },
  { 160, 0xFF, &eyesFramesreact_heat[5] },
  { 160, 0xFF, &eyesFramesreact_heat[6] },
  { 160, 0xFF, &eyesFramesreact_heat[7] },
  { 160, 0xFF, &eyesFramesreact_heat[8] },
  { 160, 0xFF, &eyesFramesreact_heat[9] },
  { 160, 0xFF, &eyesFramesreact_heat[10] },
  { 160, 0xFF, &eyesFramesreact_heat[11] }
};

// react_too_close: 11 keyframes, 5 frames, 1960 ms
static const eyes_frame_t eyesFramesreact_too_close[5] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00011100,
      0b00100010,
      0b00101010,
      0b00101010,
      0b00100010,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00011100,
      0b00100010,
      0b00101010,
      0b00101010,
      0b00100010,
      0b00011100,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00011100,
      0b00100010,
      0b00101010,
      0b00100010,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00011100,
      0b00100010,
      0b00101010,
      0b00100010,
      0b00011100,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000000,
      0b00001110,
      0b00100010,
      0b00101010,
      0b00100010,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b01110000,
      0b01000100,
      0b01010100,
      0b01000100,
      0b00111000,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00000000,
      0b00001110,
      0b00110010,
      0b01001010,
      0b01000010,
      0b00111100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b01110000,
      0b01001100,
      0b01010010,
      0b01000010,
      0b00111100,
      0b00000000
    }
  },
  { // 4
    { // left
      0b00000000,
      0b00000000,
      0b00011100,
      0b01100100,
      0b10010100,
      0b10000100,
      0b01111000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00111000,
      0b00100110,
      0b00101001,
      0b00100001,
      0b00011110,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationreact_too_close[] PROGMEM = {
  { 120, 0xFF, &eyesFramesreact_too_close[0] },
  { 90, 0xCC, &eyesFramesreact_too_close[1] },
  { 90, 0xAA, &eyesFramesreact_too_close[2] },
  { 300, 0x88, &eyesFramesreact_too_close[3] },
  { 110, 0x88, &eyesFramesreact_too_close[4] },
  { 110, 0x88, &eyesFramesreact_too_close[3] },
  { 110, 0x88, &eyesFramesreact_too_close[4] },
  { 600, 0x88, &eyesFramesreact_too_close[3] },
  { 90, 0xAA, &eyesFramesreact_too_close[2] },
  { 90, 0xCC, &eyesFramesreact_too_close[1] },
  { 250, 0xFF, &eyesFramesreact_too_close[0] }
};

// mood_lonely: 8 keyframes, 5 frames, 5200 ms
static const eyes_frame_t eyesFramesmood_lonely[5] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00001100,
      0b00111110,
      0b01101110,
      0b01100110,
      0b01100110,
      0b00111100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00110000,
      0b01111100,
      0b01101110,
      0b01100110,
      0b01100110,
      0b00111100,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00001100,
      0b00111110,
      0b01011110,
      0b01001110,
      0b01001110,
      0b00111100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00110000,
      0b01111100,
      0b01011110,
      0b01001110,
      0b01001110,
      0b00111100,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00001100,
      0b00111110,
      0b01110110,
      0b01110010,
      0b01110010,
      0b00111100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00110000,
      0b01111100,
      0b01110110,
      0b01110010,
      0b01110010,
      0b00111100,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b01111110,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 4
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b01111110,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111110,
      0b01111110,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationmood_lonely[] PROGMEM = {
  { 1200, 0x99, &eyesFramesmood_lonely[0] },
  { 600, 0x99, &eyesFramesmood_lonely[1] },
  { 300, 0x99, &eyesFramesmood_lonely[0] },
  { 600, 0x99, &eyesFramesmood_lonely[2] },
  { 300, 0x99, &eyesFramesmood_lonely[0] },
  { 700, 0x66, &eyesFramesmood_lonely[3] },
  { 500, 0x55, &eyesFramesmood_lonely[4] },
  { 1000, 0x99, &eyesFramesmood_lonely[0] }
};

// react_Prev: 9 keyframes, 8 frames, 1800 ms
static const eyes_frame_t eyesFramesreact_Prev[8] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00001010,
      0b00010100,
      0b00101000,
      0b01010000,
      0b00101000,
      0b00010100,
      0b00001010
    },
    { // right
      0b00000000,
      0b00001010,
      0b00010100,
      0b00101000,
      0b01010000,
      0b00101000,
      0b00010100,
      0b00001010
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00010100,
      0b00101000,
      0b01010000,
      0b10100000,
      0b01010000,
      0b00101000,
      0b00010100
    },
    { // right
      0b00000000,
      0b00010100,
      0b00101000,
      0b01010000,
      0b10100000,
      0b01010000,
      0b00101000,
      0b00010100
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00101000,
      0b01010000,
      0b10100000,
      0b01000001,
      0b10100000,
      0b01010000,
      0b00101000
    },
    { // right
      0b00000000,
      0b00101000,
      0b01010000,
      0b10100000,
      0b01000001,
      0b10100000,
      0b01010000,
      0b00101000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b01010000,
      0b10100000,
      0b01000001,
      0b10000010,
      0b01000001,
      0b10100000,
      0b01010000
    },
    { // right
      0b00000000,
      0b01010000,
      0b10100000,
      0b01000001,
      0b10000010,
      0b01000001,
      0b10100000,
      0b01010000
    }
  },
  { // 4
    { // left
      0b00000000,
      0b10100000,
      0b01000001,
      0b10000010,
      0b00000101,
      0b10000010,
      0b01000001,
      0b10100000
    },
    { // right
      0b00000000,
      0b10100000,
      0b01000001,
      0b10000010,
      0b00000101,
      0b10000010,
      0b01000001,
      0b10100000
    }
  },
  { // 5
    { // left
      0b00000000,
      0b01000001,
      0b10000010,
      0b00000101,
      0b00001010,
      0b00000101,
      0b10000010,
      0b01000001
    },
    { // right
      0b00000000,
      0b01000001,
      0b10000010,
      0b00000101,
      0b00001010,
      0b00000101,
      0b10000010,
      0b01000001
    }
  },
  { // 6
    { // left
      0b00000000,
      0b10000010,
      0b00000101,
      0b00001010,
      0b00010100,
      0b00001010,
      0b00000101,
      0b10000010
    },
    { // right
      0b00000000,
      0b10000010,
      0b00000101,
      0b00001010,
      0b00010100,
      0b00001010,
      0b00000101,
      0b10000010
    }
  },
  { // 7
    { // left
      0b00000000,
      0b00000101,
      0b00001010,
      0b00010100,
      0b00101000,
      0b00010100,
      0b00001010,
      0b00000101
    },
    { // right
      0b00000000,
      0b00000101,
      0b00001010,
      0b00010100,
      0b00101000,
      0b00010100,
      0b00001010,
      0b00000101
    }
  }
};

static const keyframe_t eyesAnimationreact_Prev[] PROGMEM = {
  { 200, 0xFF, &eyesFramesreact_Prev[0] },
  { 200, 0xFF, &eyesFramesreact_Prev[1] },
  { 200, 0xFF, &eyesFramesreact_Prev[2] },
  { 200, 0xFF, &eyesFramesreact_Prev[3] },
  { 200, 0xFF, &eyesFramesreact_Prev[4] },
  { 200, 0xFF, &eyesFramesreact_Prev[5] },
  { 200, 0xFF, &eyesFramesreact_Prev[6] },
  { 200, 0xFF, &eyesFramesreact_Prev[7] },
  { 200, 0xFF, &eyesFramesreact_Prev[0] }
};

// react_Next: 9 keyframes, 8 frames, 1800 ms
static const eyes_frame_t eyesFramesreact_Next[8] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b01010000,
      0b00101000,
      0b00010100,
      0b00001010,
      0b00010100,
      0b00101000,
      0b01010000
    },
    { // right
      0b00000000,
      0b01010000,
      0b00101000,
      0b00010100,
      0b00001010,
      0b00010100,
      0b00101000,
      0b01010000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00101000,
      0b00010100,
      0b00001010,
      0b00000101,
      0b00001010,
      0b00010100,
      0b00101000
    },
    { // right
      0b00000000,
      0b00101000,
      0b00010100,
      0b00001010,
      0b00000101,
      0b00001010,
      0b00010100,
      0b00101000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00010100,
      0b00001010,
      0b00000101,
      0b10000010,
      0b00000101,
      0b00001010,
      0b00010100
    },
    { // right
      0b00000000,
      0b00010100,
      0b00001010,
      0b00000101,
      0b10000010,
      0b00000101,
      0b00001010,
      0b00010100
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00001010,
      0b00000101,
      0b10000010,
      0b01000001,
      0b10000010,
      0b00000101,
      0b00001010
    },
    { // right
      0b00000000,
      0b00001010,
      0b00000101,
      0b10000010,
      0b01000001,
      0b10000010,
      0b00000101,
      0b00001010
    }
  },
  { // 4
    { // left
      0b00000000,
      0b00000101,
      0b10000010,
      0b01000001,
      0b10100000,
      0b01000001,
      0b10000010,
      0b00000101
    },
    { // right
      0b00000000,
      0b00000101,
      0b10000010,
      0b01000001,
      0b10100000,
      0b01000001,
      0b10000010,
      0b00000101
    }
  },
  { // 5
    { // left
      0b00000000,
      0b10000010,
      0b01000001,
      0b10100000,
      0b01010000,
      0b10100000,
      0b01000001,
      0b10000010
    },
    { // right
      0b00000000,
      0b10000010,
      0b01000001,
      0b10100000,
      0b01010000,
      0b10100000,
      0b01000001,
      0b10000010
    }
  },
  { // 6
    { // left
      0b00000000,
      0b01000001,
      0b10100000,
      0b01010000,
      0b00101000,
      0b01010000,
      0b10100000,
      0b01000001
    },
    { // right
      0b00000000,
      0b01000001,
      0b10100000,
      0b01010000,
      0b00101000,
      0b01010000,
      0b10100000,
      0b01000001
    }
  },
  { // 7
    { // left
      0b00000000,
      0b10100000,
      0b01010000,
      0b00101000,
      0b00010100,
      0b00101000,
      0b01010000,
      0b10100000
    },
    { // right
      0b00000000,
      0b10100000,
      0b01010000,
      0b00101000,
      0b00010100,
      0b00101000,
      0b01010000,
      0b10100000
    }
  }
};

static const keyframe_t eyesAnimationreact_Next[] PROGMEM = {
  { 200, 0xFF, &eyesFramesreact_Next[0] },
  { 200, 0xFF, &eyesFramesreact_Next[1] },
  { 200, 0xFF, &eyesFramesreact_Next[2] },
  { 200, 0xFF, &eyesFramesreact_Next[3] },
  { 200, 0xFF, &eyesFramesreact_Next[4] },
  { 200, 0xFF, &eyesFramesreact_Next[5] },
  { 200, 0xFF, &eyesFramesreact_Next[6] },
  { 200, 0xFF, &eyesFramesreact_Next[7] },
  { 200, 0xFF, &eyesFramesreact_Next[0] }
};

// react_sleepy: 9 keyframes, 5 frames, 2100 ms
static const eyes_frame_t eyesFramesreact_sleepy[5] PROGMEM = {
  { // 0
    { // left
      0b00000000,
      0b00111000,
      0b01000100,
      0b01010100,
      0b01010100,
      0b01000100,
      0b00111000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00011100,
      0b00100010,
      0b00101010,
      0b00101010,
      0b00100010,
      0b00011100,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b00000000,
      0b00111000,
      0b01000100,
      0b01010100,
      0b01000100,
      0b00111000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00011100,
      0b00100010,
      0b00101010,
      0b00100010,
      0b00011100,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111000,
      0b01010100,
      0b01000100,
      0b00111000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011100,
      0b00101010,
      0b00100010,
      0b00011100,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111000,
      0b01010100,
      0b00111000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00011100,
      0b00101010,
      0b00011100,
      0b00000000,
      0b00000000
    }
  },
  { // 4
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b01111100,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00111110,
      0b00000000,
      0b00000000,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationreact_sleepy[] PROGMEM = {
  { 200, 0xFF, &eyesFramesreact_sleepy[0] },
  { 200, 0xCC, &eyesFramesreact_sleepy[1] },
  { 200, 0x99, &eyesFramesreact_sleepy[2] },
  { 200, 0xCC, &eyesFramesreact_sleepy[1] },
  { 200, 0xFF, &eyesFramesreact_sleepy[0] },
  { 200, 0xCC, &eyesFramesreact_sleepy[1] },
  { 200, 0x88, &eyesFramesreact_sleepy[2] },
  { 200, 0x55, &eyesFramesreact_sleepy[3] },
  { 500, 0x22, &eyesFramesreact_sleepy[4] }
};

// react_sunglasses: 17 keyframes, 12 frames, 2320 ms
static const eyes_frame_t eyesFramesreact_sunglasses[12] PROGMEM = {
  { // 0
    { // left
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 1
    { // left
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 2
    { // left
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000,
      0b00000000,
      0b00000000
    }
  },
  { // 3
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000,
      0b00000000
    }
  },
  { // 4
    { // left
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    }
  },
  { // 5
    { // left
      0b00000000,
      0b00000000,
      0b00010000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000010,
      0b00000111,
      0b00000010,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    }
  },
  { // 6
    { // left
      0b00000000,
      0b00010000,
      0b00111000,
      0b00010000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000010,
      0b00000111,
      0b00000010,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    }
  },
  { // 7
    { // left
      0b00000000,
      0b00000000,
      0b00010000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000010,
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    }
  },
  { // 8
    { // left
      0b00000000,
      0b00100000,
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00000000,
      0b00001000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    }
  },
  { // 9
    { // left
      0b00100000,
      0b01110000,
      0b00100000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000000,
      0b00001000,
      0b00011100,
      0b00001000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    }
  },
  { // 10
    { // left
      0b00000000,
      0b00001000,
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000010,
      0b00000000,
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    }
  },
  { // 11
    { // left
      0b00001000,
      0b00011100,
      0b00001000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    },
    { // right
      0b00000111,
      0b00000010,
      0b00000000,
      0b00000000,
      0b11111111,
      0b00111110,
      0b00011100,
      0b00000000
    }
  }
};

static const keyframe_t eyesAnimationreact_sunglasses[] PROGMEM = {
  { 200, 0xFF, &eyesFramesreact_sunglasses[0] },
  { 200, 0xFF, &eyesFramesreact_sunglasses[1] },
  { 200, 0xFF, &eyesFramesreact_sunglasses[2] },
  { 200, 0xFF, &eyesFramesreact_sunglasses[3] },
  { 200, 0xFF, &eyesFramesreact_sunglasses[4] },
  { 80, 0xFF, &eyesFramesreact_sunglasses[5] },
  { 80, 0xFF, &eyesFramesreact_sunglasses[6] },
  { 80, 0xFF, &eyesFramesreact_sunglasses[7] },
  { 200, 0xFF, &eyesFramesreact_sunglasses[4] },
  { 80, 0xFF, &eyesFramesreact_sunglasses[8] },
  { 80, 0xFF, &eyesFramesreact_sunglasses[9] },
  { 80, 0xFF, &eyesFramesreact_sunglasses[8] },
  { 200, 0xFF, &eyesFramesreact_sunglasses[4] },
  { 80, 0xFF, &eyesFramesreact_sunglasses[10] },
  { 80, 0xFF, &eyesFramesreact_sunglasses[11] },
  { 80, 0xFF, &eyesFramesreact_sunglasses[10] },
  { 200, 0xFF, &eyesFramesreact_sunglasses[4] }
};

const animation_t eyeAnimationMap[EYES_ANIMATION_COUNT] = {
  [EYES_ANIMATION_MOOD_HAPPY] = { eyesAnimationmood_happy, ARRAY_SIZE(eyesAnimationmood_happy), 1 },
  [EYES_ANIMATION_REACT_SMILE] = { eyesAnimationreact_smile, ARRAY_SIZE(eyesAnimationreact_smile), 1 },
  [EYES_ANIMATION_REACT_LOOK_RIGHT] = { eyesAnimationreact_look_right, ARRAY_SIZE(eyesAnimationreact_look_right), 1 },
  [EYES_ANIMATION_REACT_LOOK_LEFT] = { eyesAnimationreact_look_left, ARRAY_SIZE(eyesAnimationreact_look_left), 1 },
  [EYES_ANIMATION_REACT_LOOK_FRONT] = { eyesAnimationreact_look_front, ARRAY_SIZE(eyesAnimationreact_look_front), 1 },
  [EYES_ANIMATION_REACT_HEART] = { eyesAnimationreact_heart, ARRAY_SIZE(eyesAnimationreact_heart), 1 },
  [EYES_ANIMATION_MOOD_SAD] = { eyesAnimationmood_sad, ARRAY_SIZE(eyesAnimationmood_sad), 1 },
  [EYES_ANIMATION_MOOD_BORED] = { eyesAnimationmood_bored, ARRAY_SIZE(eyesAnimationmood_bored), 1 },
  [EYES_ANIMATION_REACT_ANNOYED] = { eyesAnimationreact_annoyed, ARRAY_SIZE(eyesAnimationreact_annoyed), 1 },
  [EYES_ANIMATION_MOOD_IDLE] = { eyesAnimationmood_idle, ARRAY_SIZE(eyesAnimationmood_idle), 1 },
  [EYES_ANIMATION_MOOD_CRY] = { eyesAnimationmood_cry, ARRAY_SIZE(eyesAnimationmood_cry), 1 },
  [EYES_ANIMATION_REACT_SMILE_SPARKLE] = { eyesAnimationreact_smile_sparkle, ARRAY_SIZE(eyesAnimationreact_smile_sparkle), 1 },
  [EYES_ANIMATION_REACT_COLD] = { eyesAnimationreact_cold, ARRAY_SIZE(eyesAnimationreact_cold), 1 },
  [EYES_ANIMATION_REACT_HEAT] = { eyesAnimationreact_heat, ARRAY_SIZE(eyesAnimationreact_heat), 1 },
  [EYES_ANIMATION_REACT_TOO_CLOSE] = { eyesAnimationreact_too_close, ARRAY_SIZE(eyesAnimationreact_too_close), 1 },
  [EYES_ANIMATION_MOOD_LONELY] = { eyesAnimationmood_lonely, ARRAY_SIZE(eyesAnimationmood_lonely), 1 },
  [EYES_ANIMATION_REACT_PREV] = { eyesAnimationreact_Prev, ARRAY_SIZE(eyesAnimationreact_Prev), 1 },
  [EYES_ANIMATION_REACT_NEXT] = { eyesAnimationreact_Next, ARRAY_SIZE(eyesAnimationreact_Next), 1 },
  [EYES_ANIMATION_REACT_SLEEPY] = { eyesAnimationreact_sleepy, ARRAY_SIZE(eyesAnimationreact_sleepy), 1 },
  [EYES_ANIMATION_REACT_SUNGLASSES] = { eyesAnimationreact_sunglasses, ARRAY_SIZE(eyesAnimationreact_sunglasses), 1 }
};
