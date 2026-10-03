package ma.hbpremium.pointage.ui.login

import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.test.setMain
import ma.hbpremium.pointage.data.api.ApiException
import ma.hbpremium.pointage.data.api.ApiFailure
import ma.hbpremium.pointage.data.auth.AuthRepository
import ma.hbpremium.pointage.data.auth.Session
import ma.hbpremium.pointage.ui.UiError
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test

private class FakeAuth : AuthRepository {
    val sessionFlow = MutableStateFlow<Session?>(null)
    override val session: StateFlow<Session?> = sessionFlow
    var failure: ApiFailure? = null
    var gate: CompletableDeferred<Unit>? = null
    val calls = mutableListOf<Pair<String, String>>()

    override suspend fun login(
        login: String,
        pin: String,
    ) {
        calls += login to pin
        gate?.await()
        failure?.let { throw ApiException(it) }
        sessionFlow.value = Session("Hassan El Amrani")
    }

    override suspend fun logout() {
        sessionFlow.value = null
    }

    override suspend fun refreshAccessToken(): String? = null
}

@OptIn(ExperimentalCoroutinesApi::class)
class LoginViewModelTest {
    private val auth = FakeAuth()

    @Before
    fun setUp() = Dispatchers.setMain(UnconfinedTestDispatcher())

    @After
    fun tearDown() = Dispatchers.resetMain()

    @Test
    fun `submit is disabled until login and a 4+ digit PIN are entered`() {
        val vm = LoginViewModel(auth)
        assertFalse(vm.uiState.value.canSubmit)
        vm.onLoginChange("EMP-001")
        vm.onPinChange("12")
        assertFalse(vm.uiState.value.canSubmit)
        vm.onPinChange("1234")
        assertTrue(vm.uiState.value.canSubmit)
    }

    @Test
    fun `PIN keeps digits only`() {
        val vm = LoginViewModel(auth)
        vm.onPinChange("12a3-4")
        assertEquals("1234", vm.uiState.value.pin)
    }

    @Test
    fun `successful login signs in and clears the form`() =
        runTest {
            val vm = LoginViewModel(auth)
            vm.onLoginChange("EMP-001")
            vm.onPinChange("123456")
            vm.submit()
            assertEquals(listOf("EMP-001" to "123456"), auth.calls)
            assertEquals("Hassan El Amrani", auth.session.value?.employeeName)
            assertEquals(LoginUiState(), vm.uiState.value)
        }

    @Test
    fun `busy while the request is in flight, and double submit is ignored`() =
        runTest {
            auth.gate = CompletableDeferred()
            val vm = LoginViewModel(auth)
            vm.onLoginChange("EMP-001")
            vm.onPinChange("123456")
            vm.submit()
            assertTrue(vm.uiState.value.busy)
            vm.submit()
            assertEquals(1, auth.calls.size)
            auth.gate!!.complete(Unit)
            assertFalse(vm.uiState.value.busy)
        }

    @Test
    fun `invalid credentials show an error and clear the PIN`() =
        runTest {
            auth.failure = ApiFailure.Http(401, "INVALID_CREDENTIALS", "Invalid login or password")
            val vm = LoginViewModel(auth)
            vm.onLoginChange("EMP-001")
            vm.onPinChange("000000")
            vm.submit()
            val state = vm.uiState.value
            assertEquals(UiError.InvalidCredentials, state.error)
            assertEquals("", state.pin)
            assertFalse(state.busy)
            assertNull(auth.session.value)
        }

    @Test
    fun `inactive employee and network errors are mapped`() =
        runTest {
            val vm = LoginViewModel(auth)
            vm.onLoginChange("EMP-001")

            auth.failure = ApiFailure.Http(403, "INACTIVE_EMPLOYEE", "Employee inactive")
            vm.onPinChange("123456")
            vm.submit()
            assertEquals(UiError.Inactive, vm.uiState.value.error)

            auth.failure = ApiFailure.Network
            vm.onPinChange("123456")
            vm.submit()
            assertEquals(UiError.Network, vm.uiState.value.error)
        }
}
