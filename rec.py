#!/usr/bin/env python3

# Copyright 2025 Dual Tachyon
# https://github.com/DualTachyon
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
#     Unless required by applicable law or agreed to in writing, software
#     distributed under the License is distributed on an "AS IS" BASIS,
#     WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#     See the License for the specific language governing permissions and
#     limitations under the License.

from binascii import hexlify
from struct import unpack, pack
from serial import Serial
from sys import argv, exit

REC_TYPES = {
        0: 'RX ANA',
        1: 'RX DMR',
        2: 'TX ANA',
        3: 'RX DMR',
        4: 'Local 5?',
        5: 'Local 6?',
}

def rec_play(s, args):
    if len(args) != 1:
        print('Recording index missing!')
        exit(1)

    s.write(b'recording')
    ret = s.read(3)

    # [ 0x5A, 32bit recording index in big endian, any non 0x00 value = play, 8bit checksum, 0x06 ]
    b = [ 0x5A, *pack('>I', int(args[0])), 0x01 ]
    csum = sum(b) & 0xFF
    s.write(bytes(b + [ csum, 0x06 ]))
    ret = ord(s.read(1))
    if ret == 6:
        print('Recording playing...')
    elif ret == 10:
        print('Checksum error!')
    elif ret == 11:
        print('Existing recording is playing!')
    else:
        print('Unknown error code %d' % ret)

def rec_stop(s, args):
    s.write(b'recording')
    ret = s.read(3)
    # [ 0x5A, any 32bit recording index , 0x00 = stop, 8bit checksum, 0x06 ]
    s.write(bytes([ 0x5A, 0x00, 0x00, 0x00, 0x00, 0x00, 0x5A, 0x06 ]))
    ret = s.read(1)
    print('Recording stopped...')

def rec_list(s, args):
    s.write(b'recording')
    ret = s.read(3)

    # Get number of recordings available
    # [ 0x58, any 32bit recording index , any checksum ]
    s.write(bytearray([ 0x58, 0x00, 0x00, 0x00, 0x00, 0x00 ]))
    ret = s.read(6)
    # [ 0x58, 32bit count in big endian, 0x06 ]
    count = unpack('>I', ret[1:5])[0]
    print('%d recordings' % count)

    for i in range(count):
        # Get recording metadata
        # [ 0x58, 32bit recording index in big endian, any checksum ]
        s.write(bytes([0x56, *pack('>I', i), 0x00]))
        ret = s.read(38)
        if ret[0] != 0x56:
            print('Invalid entry detectd! Aborting...')
            break

        # The values from "32bit real index" and beyond are in little endian
        # [ 0x56, 32bit index, 32bit real index, 32bit address, 32bit byte length, 16 bit duration, year, month, day, hour, minute, type, ??, ??, ??, 32bit BCD DMR ID, ??, ??, ??, ??, 0x06 ]
        # The "real" index is the one recorded in chronological order. So the very first recording would start at 0, whereas the protocol the 0 index is the last recording and goes in reverse chronological order
        tag = unpack('<I', ret[5:9])[0]
        length = unpack('<I', ret[13:17])[0]
        duration = unpack('<H', ret[17:19])[0]
        duration = '%dm%02d' % (duration // 60, duration % 60)
        if ret[25] == 1 or ret[25] == 3:
            dmr_id = '%X' % unpack('>I', ret[29:33])[0]
        else:
            dmr_id = 'N/A'
        try:
            rec_type = REC_TYPES[ret[25]]
        except:
            rec_type = '%02X' % ret[25]

        print('Recording %d: %4d/%02d/%02d %02d:%02d, Duration: %s, Type: %s, From: %s' % (i, (ret[20] << 8) | ret[19], ret[21], ret[22], ret[23], ret[24], duration, rec_type, dmr_id))

def reboot(s, args):
    s.write(b'END')
    ret = s.read(3)

commands = {
        'play': rec_play,
        'stop': rec_stop,
        'list': rec_list,
        'reboot': reboot,
}

if len(argv) < 3:
    print('Usage: %s <serial port> <command> [arguments]' % argv[0])
    exit(1)

try:
    command = commands[argv[2]]
except:
    print('Unknown command')
    exit(1)

s = Serial(argv[1], baudrate=4000000, timeout=1.00)
command(s, argv[3:])
exit(0)

