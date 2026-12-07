set pagination off
set confirm off
set height 0
set width 0
set print pretty on

echo \n===== STEP 1: load host-side unstripped symbols =====\n
file @APP_DBG@

echo \n===== STEP 2: set sysroot to the cross toolchain sysroot =====\n
set sysroot @SYSROOT@

echo \n===== STEP 3: connect to gdbserver over TCP =====\n
target remote 127.0.0.1:12345

echo \n===== STEP 4: breakpoint at main, continue =====\n
break main
continue
info args
print argc
print argv[0]
print argv[1]

echo \n===== STEP 5: breakpoint at move_player, continue =====\n
break move_player
continue
info args
info locals
print *g

echo \n===== STEP 6: single stepping inside move_player =====\n
next
next
info locals
print g->px
print g->py
print g->steps

echo \n===== STEP 7: backtrace =====\n
bt
bt 3

echo \n===== STEP 8: run to the next move_player hit, inspect score =====\n
continue
info locals
print g->score
print g->steps

echo \n===== STEP 9: remove breakpoints and run to completion =====\n
delete breakpoints
continue

echo \n===== DEBUG SESSION END =====\n